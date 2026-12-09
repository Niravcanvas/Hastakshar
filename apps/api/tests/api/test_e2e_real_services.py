from __future__ import annotations

import base64
import hashlib
import io
import json
from collections.abc import AsyncIterator, Iterator
from typing import Any
from uuid import UUID

import httpx
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient

from app.config import Settings
from app.deps import get_conn, get_http_client, get_redis, get_s3_client, get_settings
from app.main import create_app
from app.services.otp.codes import hash_code
from tests.fakes import FakeConn, FakeRedis, InMemoryDB


class _StubS3Client:
    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], tuple[bytes, str]] = {}
        self.presign_calls: list[tuple[str, dict[str, Any], int, str]] = []

    def generate_presigned_url(
        self,
        operation: str,
        *,
        Params: dict[str, Any],
        ExpiresIn: int,
        HttpMethod: str,
    ) -> str:
        self.presign_calls.append((operation, Params, ExpiresIn, HttpMethod))
        return f"https://s3.stub/{Params['Bucket']}/{Params['Key']}?method={HttpMethod}"

    def put_object(self, *, Bucket: str, Key: str, Body: bytes, ContentType: str) -> None:
        self.objects[(Bucket, Key)] = (Body, ContentType)

    def head_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:
        if (Bucket, Key) not in self.objects:
            raise ClientError(
                {
                    "Error": {"Code": "404", "Message": "Not Found"},
                    "ResponseMetadata": {"HTTPStatusCode": 404},
                },
                "HeadObject",
            )
        data, content_type = self.objects[(Bucket, Key)]
        return {
            "ContentLength": len(data),
            "ContentType": content_type,
            "ETag": '"stub-etag"',
        }

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:
        if (Bucket, Key) not in self.objects:
            raise ClientError(
                {"Error": {"Code": "NoSuchKey", "Message": "Not found"}},
                "GetObject",
            )
        data, _ = self.objects[(Bucket, Key)]
        return {"Body": io.BytesIO(data)}


def test_i7_e2e_create_app_real_services_with_outermost_overrides() -> None:
    db = InMemoryDB()
    conn = FakeConn(db)
    redis = FakeRedis()
    s3_stub = _StubS3Client()
    http_calls: list[tuple[str, dict[str, Any]]] = []
    fake_wav = b"RIFF\x24\x00\x00\x00WAVEfmt "
    encoded_wav = base64.b64encode(fake_wav).decode("ascii")

    def http_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        http_calls.append((str(request.url), body))
        if str(request.url) == "https://generativelanguage.googleapis.com/v1beta/interactions":
            model = body.get("model")
            if model == "gemini-4-hydrogen":
                if body.get("response_format", {}).get("mime_type") == "application/json":
                    return httpx.Response(
                        200,
                        json={
                            "steps": [
                                {
                                    "type": "model_output",
                                    "content": [
                                        {"type": "text", "text": '{"intent": "smalltalk"}'}
                                    ],
                                }
                            ]
                        },
                    )
                reply_txt = "नमस्ते! मैं आपकी मदद के लिए तैयार हूँ।"
                return httpx.Response(
                    200,
                    json={
                        "steps": [
                            {
                                "type": "model_output",
                                "content": [{"type": "text", "text": reply_txt}],
                            }
                        ]
                    },
                )
            if model == "gemini-3.8-flash-tts":
                return httpx.Response(
                    200,
                    json={
                        "steps": [
                            {
                                "type": "model_output",
                                "content": [{"type": "audio", "data": encoded_wav}],
                            }
                        ]
                    },
                )
        raise AssertionError(f"Unexpected HTTP call: {request.url}")

    settings = Settings(
        _env_file=None,
        app_env="test",
        demo_mode=True,
        demo_otp="654321",
        jwt_secret="e2e-real-services-secret",
        gemini_api_key="test-gemini-key",
        s3_bucket="hastakshar-media",
        session_ttl_seconds=3600,
    )

    app = create_app()

    def override_conn() -> Iterator[FakeConn]:
        yield conn

    async def override_redis() -> FakeRedis:
        return redis

    async def override_http_client() -> AsyncIterator[httpx.AsyncClient]:
        async with httpx.AsyncClient(transport=httpx.MockTransport(http_handler)) as client:
            yield client

    app.dependency_overrides[get_conn] = override_conn
    app.dependency_overrides[get_redis] = override_redis
    app.dependency_overrides[get_http_client] = override_http_client
    app.dependency_overrides[get_s3_client] = lambda: s3_stub
    app.dependency_overrides[get_settings] = lambda: settings

    with TestClient(app) as client:
        # 1. OTP request (real DemoModeOTP + HMAC hash_code)
        req_resp = client.post("/api/v1/auth/otp/request", json={"phone": "+919876543210"})
        assert req_resp.status_code == 202
        req_data = req_resp.json()
        assert req_data["mock"] is True
        challenge_id = UUID(req_data["challenge_id"])
        assert db.otp_challenges[challenge_id]["code_hash"] == hash_code(
            challenge_id, "654321", secret="e2e-real-services-secret"
        )

        # 2. OTP verify (real verify_code + session issuance)
        ver_resp = client.post(
            "/api/v1/auth/otp/verify",
            json={"challenge_id": str(challenge_id), "code": "654321"},
        )
        assert ver_resp.status_code == 200
        ver_data = ver_resp.json()
        assert ver_data["is_new"] is True
        artisan_id = ver_data["artisan"]["id"]
        headers = {"Authorization": f"Bearer {ver_data['session_token']}"}

        # 3. Create piece
        piece_resp = client.post(
            "/api/v1/pieces",
            headers=headers,
            json={"title": "E2E Ikat Stole"},
        )
        assert piece_resp.status_code == 201
        piece_id = piece_resp.json()["id"]

        # 4. Upload URL (real key_for + real S3Storage.presign_put)
        photo_bytes = b"\xff\xd8\xff\xe0e2e-jpeg-bytes"
        photo_sha = hashlib.sha256(photo_bytes).hexdigest()
        up_resp = client.post(
            f"/api/v1/pieces/{piece_id}/photos/upload-url",
            headers=headers,
            json={"content_type": "image/jpeg", "sha256": photo_sha, "bytes": len(photo_bytes)},
        )
        assert up_resp.status_code == 200
        photo_key = up_resp.json()["photo_key"]
        assert photo_key.startswith(f"artisans/{artisan_id}/pieces/{piece_id}/")
        assert up_resp.json()["upload_url"].startswith(
            f"https://s3.stub/hastakshar-media/{photo_key}"
        )

        # Simulate client direct PUT to S3, then 5. Register photo (real S3Storage.head + get_bytes)
        s3_stub.put_object(
            Bucket="hastakshar-media",
            Key=photo_key,
            Body=photo_bytes,
            ContentType="image/jpeg",
        )
        reg_resp = client.post(
            f"/api/v1/pieces/{piece_id}/photos",
            headers=headers,
            json={"photo_key": photo_key, "sha256": photo_sha},
        )
        assert reg_resp.status_code == 200
        assert reg_resp.json()["photos"] == [
            {"key": photo_key, "sha256": photo_sha, "bytes": len(photo_bytes)}
        ]

        # 6. POST /api/v1/turn text (real GeminiLLM + real GeminiTTS + real S3Storage)
        turn_resp = client.post(
            "/api/v1/turn",
            headers=headers,
            json={"piece_id": piece_id, "text": "namaste", "channel": "pwa"},
        )
        assert turn_resp.status_code == 200
        turn_data = turn_resp.json()
        assert turn_data["reply"]["text_native"] == "नमस्ते! मैं आपकी मदद के लिए तैयार हूँ।"
        assert turn_data["degraded"] == []
        audio_key = f"artisans/{artisan_id}/audio/{turn_data['turn_id']}.wav"
        assert turn_data["reply"]["audio_url"].startswith(
            f"https://s3.stub/hastakshar-media/{audio_key}"
        )
        assert ("hastakshar-media", audio_key) in s3_stub.objects
        assert turn_data["piece"]["id"] == piece_id
        assert len(turn_data["piece"]["photos"]) == 1
        assert len(http_calls) == 3
        assert (
            http_calls[0][0]
            == "https://generativelanguage.googleapis.com/v1beta/interactions"
        )
        assert (
            http_calls[1][0]
            == "https://generativelanguage.googleapis.com/v1beta/interactions"
        )
        assert (
            http_calls[2][0]
            == "https://generativelanguage.googleapis.com/v1beta/interactions"
        )
