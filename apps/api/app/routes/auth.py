from __future__ import annotations

import re
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.db.repos import artisans, auth_sessions
from app.db.repos import otp as otp_repo
from app.deps import (
    ArtisanDep,
    ArtisanOut,
    ConnDep,
    ConnFactoryDep,
    OTPDep,
    RedisDep,
    SettingsDep,
    api_error,
    check_rate_limit,
    extract_bearer_token,
    hash_token,
    serialize_artisan,
    tx_context,
)
from app.domain.canonical import to_utc_iso
from app.services.otp.codes import hash_code, new_code, verify_code

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

OTP_TTL_SECONDS = 600
_E164_RE = re.compile(r"^\+[1-9]\d{6,14}$")
_OTP_CODE_RE = re.compile(r"^\d{4,8}$")


class OtpRequestBody(BaseModel):
    """Request body for POST /auth/otp/request."""

    model_config = ConfigDict(extra="forbid")

    phone: str

    @field_validator("phone")
    @classmethod
    def validate_e164(cls, value: str) -> str:
        cleaned = value.strip()
        if not _E164_RE.fullmatch(cleaned):
            raise ValueError("phone must be a valid E.164 number (e.g. +919876543210)")
        return cleaned


class OtpRequestResponse(BaseModel):
    """Response body for POST /auth/otp/request."""

    challenge_id: str
    expires_in: int
    mock: bool


class OtpVerifyBody(BaseModel):
    """Request body for POST /auth/otp/verify."""

    model_config = ConfigDict(extra="forbid")

    challenge_id: UUID
    code: str = Field(min_length=4, max_length=8)

    @field_validator("code")
    @classmethod
    def validate_code(cls, value: str) -> str:
        cleaned = value.strip()
        if not _OTP_CODE_RE.fullmatch(cleaned):
            raise ValueError("code must be 4 to 8 digits")
        return cleaned


class OtpVerifyResponse(BaseModel):
    """Response body for POST /auth/otp/verify."""

    session_token: str
    expires_at: str
    artisan: ArtisanOut
    is_new: bool


@router.post(
    "/otp/request",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=OtpRequestResponse,
)
async def request_otp(
    body: OtpRequestBody,
    conn_factory: ConnFactoryDep,
    redis: RedisDep,
    otp_provider: OTPDep,
    settings: SettingsDep,
) -> OtpRequestResponse:
    """Issue an OTP challenge for an E.164 phone number with rate limiting."""
    await check_rate_limit(
        redis,
        f"rl:otp:req:{body.phone}",
        limit=3,
        window_seconds=OTP_TTL_SECONDS,
    )

    if settings.demo_mode:
        code = settings.demo_otp.strip()
        if not code:
            raise api_error(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "upstream_unavailable",
                "DEMO_OTP must be configured when DEMO_MODE=true",
            )
    else:
        code = new_code()

    try:
        await otp_provider.send(body.phone, code)
    except Exception as exc:
        raise api_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "upstream_unavailable",
            "OTP delivery service unavailable",
        ) from exc

    challenge_id = uuid4()
    expires_at = datetime.now(UTC) + timedelta(seconds=OTP_TTL_SECONDS)
    code_hash = hash_code(challenge_id, code, secret=settings.jwt_secret)
    with conn_factory() as conn:
        with tx_context(conn):
            challenge = otp_repo.create_challenge(
                conn,
                challenge_id=challenge_id,
                phone=body.phone,
                code_hash=code_hash,
                expires_at=expires_at,
            )
    is_mock = bool(
        getattr(otp_provider, "is_mock", getattr(otp_provider, "mock", settings.demo_mode))
    )
    return OtpRequestResponse(
        challenge_id=str(challenge["id"]),
        expires_in=OTP_TTL_SECONDS,
        mock=is_mock,
    )


@router.post("/otp/verify", response_model=OtpVerifyResponse)
async def verify_otp(
    body: OtpVerifyBody,
    conn_factory: ConnFactoryDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> OtpVerifyResponse:
    """Verify an OTP challenge, creating the artisan on first verify and issuing a session."""
    await check_rate_limit(
        redis,
        f"rl:otp:verify:{body.challenge_id}",
        limit=5,
        window_seconds=OTP_TTL_SECONDS,
    )

    with conn_factory() as conn:
        with tx_context(conn):
            challenge = otp_repo.get_challenge(conn, body.challenge_id)

    if challenge is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "OTP challenge not found")

    if challenge.get("consumed_at") is not None:
        raise api_error(status.HTTP_409_CONFLICT, "conflict", "OTP challenge already used")

    expires_at = challenge["expires_at"]
    if isinstance(expires_at, datetime):
        expires_utc = (
            expires_at if expires_at.tzinfo is not None else expires_at.replace(tzinfo=UTC)
        )
        if expires_utc <= datetime.now(UTC):
            raise api_error(
                status.HTTP_401_UNAUTHORIZED,
                "unauthenticated",
                "OTP challenge expired",
            )

    if int(challenge.get("attempts") or 0) >= 5:
        raise api_error(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "rate_limited",
            "Too many verification attempts",
            headers={"Retry-After": str(OTP_TTL_SECONDS)},
        )

    phone = str(challenge["phone"])
    if not verify_code(
        body.challenge_id,
        body.code,
        str(challenge["code_hash"]),
        secret=settings.jwt_secret,
    ):
        with conn_factory() as conn:
            with tx_context(conn):
                otp_repo.increment_attempts(conn, body.challenge_id)
        raise api_error(status.HTTP_401_UNAUTHORIZED, "unauthenticated", "Invalid OTP code")

    expected_hash = hash_code(body.challenge_id, body.code, secret=settings.jwt_secret)
    raw_token = secrets.token_urlsafe(32)
    session_expires = datetime.now(UTC) + timedelta(seconds=settings.session_ttl_seconds)

    with conn_factory() as conn:
        with tx_context(conn):
            consumed = otp_repo.consume_challenge(
                conn,
                body.challenge_id,
                expected_hash,
                max_attempts=5,
            )
            if consumed is None:
                raise api_error(
                    status.HTTP_401_UNAUTHORIZED,
                    "unauthenticated",
                    "OTP challenge could not be verified",
                )
            artisan_row, is_new = artisans.create_if_absent(conn, phone)
            auth_sessions.create(
                conn,
                artisan_row["id"],
                token_hash=hash_token(raw_token),
                expires_at=session_expires,
            )

    return OtpVerifyResponse(
        session_token=raw_token,
        expires_at=to_utc_iso(session_expires),
        artisan=serialize_artisan(artisan_row),
        is_new=is_new,
    )


@router.post("/demo-login", response_model=OtpVerifyResponse)
def demo_login(
    body: OtpRequestBody,
    conn_factory: ConnFactoryDep,
    settings: SettingsDep,
) -> OtpVerifyResponse:
    """Issue a session token directly when DEMO_MODE=true in non-production."""
    if settings.app_env.strip().lower() == "production" or not settings.demo_mode:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Not found")

    phone = body.phone
    session_expires = datetime.now(UTC) + timedelta(seconds=settings.session_ttl_seconds)
    raw_token = secrets.token_urlsafe(32)

    with conn_factory() as conn:
        with tx_context(conn):
            artisan_row, is_new = artisans.create_if_absent(conn, phone)
            auth_sessions.create(
                conn,
                artisan_row["id"],
                token_hash=hash_token(raw_token),
                expires_at=session_expires,
            )

    return OtpVerifyResponse(
        session_token=raw_token,
        expires_at=to_utc_iso(session_expires),
        artisan=serialize_artisan(artisan_row),
        is_new=is_new,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    artisan: ArtisanDep,
    conn: ConnDep,
    authorization: Annotated[str | None, Header()] = None,
) -> Response:
    """Revoke the current bearer session token."""
    token = extract_bearer_token(authorization)
    auth_sessions.revoke(conn, artisan.id, hash_token(token))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
