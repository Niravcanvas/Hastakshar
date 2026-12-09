from __future__ import annotations

import copy
import hashlib
import hmac
import io
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from uuid import UUID

from PIL import Image, ImageFilter, ImageStat, UnidentifiedImageError
from pydantic import BaseModel, Field

from app.agents.base import AgentResult, Ctx, Intent, NeedsKind
from app.agents.kahani import grounded_in_utterance
from app.agents.prompts.darpan import (
    DARPAN_EXTRACT_SYSTEM_PROMPT,
    DARPAN_EXTRACT_USER_TEMPLATE,
    DARPAN_REPLY_SYSTEM_PROMPT,
    DARPAN_REPLY_USER_TEMPLATE,
)
from app.agents.registry import AgentRegistry
from app.db.repos import pieces
from app.domain import truth_lock
from app.domain.truth_lock import Claim
from app.services.errors import StorageError
from app.services.storage.base import validate_artisan_key

if TYPE_CHECKING:
    from app.config import Settings
    from app.services.storage import Storage

MIN_PHOTO_SHORT_EDGE_PX = 480
MIN_PHOTO_LONG_EDGE_PX = 640
ANALYSIS_MAX_EDGE_PX = 640
MIN_BLUR_LAPLACIAN_VAR = 25.0
MIN_MEAN_LUMA = 40.0
MAX_MEAN_LUMA = 225.0
WASHED_OUT_BRIGHT_MEAN = 195.0
MIN_CONTRAST_STDDEV = 18.0
OVEREXPOSED_LUMA_LEVEL = 245
MAX_OVEREXPOSED_RATIO = 0.70
DEFAULT_MAX_PHOTO_BYTES = 8 * 1024 * 1024

_ALLOWED_PHOTO_STAGES = frozenset({"DRAFT", "PHOTOS_OK"})
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_LAPLACIAN_KERNEL = ImageFilter.Kernel(
    (3, 3),
    (0, 1, 0, 1, -4, 1, 0, 1, 0),
    scale=1,
    offset=128,
)

_ISSUE_RETAKE_HINTS: dict[str, str] = {
    "resolution": "the photo is too small or taken from too far away, so move closer",
    "blur": "the photo is blurry, so hold steady and tap to focus",
    "too_dark": "the photo is too dark, so move to brighter natural light",
    "washed_out": "the photo is washed out, so avoid glare or direct flash",
    "unreadable_image": "the image file could not be read, so take a fresh photo",
}


class ExtractedAttribute(BaseModel):
    """Single attribute explicitly stated by the artisan in a turn."""

    attribute: str
    value: str
    source_quote: str | None = None


class ExtractedAttributes(BaseModel):
    """Structured extraction result from the artisan's utterance."""

    attributes: list[ExtractedAttribute] = Field(default_factory=list)


@dataclass(frozen=True, slots=True)
class PhotoQualityVerdict:
    """Deterministic quality assessment from real image bytes."""

    ok: bool
    issues: tuple[str, ...]
    width: int
    height: int


def assess_photo_quality(raw_bytes: bytes) -> PhotoQualityVerdict:
    """Inspect real image bytes read-only for resolution, blur, and exposure issues."""
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.load()
            width, height = img.size
            gray = img.convert("L")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError):
        return PhotoQualityVerdict(ok=False, issues=("unreadable_image",), width=0, height=0)

    issues: list[str] = []
    if min(width, height) < MIN_PHOTO_SHORT_EDGE_PX or max(width, height) < MIN_PHOTO_LONG_EDGE_PX:
        issues.append("resolution")

    analysis_gray = gray
    if max(width, height) > ANALYSIS_MAX_EDGE_PX:
        scale = ANALYSIS_MAX_EDGE_PX / max(width, height)
        target_w = max(1, int(width * scale))
        target_h = max(1, int(height * scale))
        analysis_gray = gray.resize((target_w, target_h), Image.Resampling.BILINEAR)

    gw, gh = analysis_gray.size
    if gw >= 3 and gh >= 3:
        # Crop 1 px border because Pillow's Kernel filter leaves edge pixels unfiltered.
        laplacian = analysis_gray.filter(_LAPLACIAN_KERNEL).crop((1, 1, gw - 1, gh - 1))
        lap_var = float(ImageStat.Stat(laplacian).var[0])
        if lap_var < MIN_BLUR_LAPLACIAN_VAR:
            issues.append("blur")

    stat = ImageStat.Stat(gray)
    mean_luma = float(stat.mean[0])
    stddev_luma = float(stat.stddev[0])
    histogram = gray.histogram()
    total_pixels = max(1, width * height)
    overexposed_ratio = sum(histogram[OVEREXPOSED_LUMA_LEVEL:]) / total_pixels

    if mean_luma < MIN_MEAN_LUMA:
        issues.append("too_dark")
    elif (
        mean_luma > MAX_MEAN_LUMA
        or (mean_luma > WASHED_OUT_BRIGHT_MEAN and stddev_luma < MIN_CONTRAST_STDDEV)
        or overexposed_ratio > MAX_OVEREXPOSED_RATIO
    ):
        issues.append("washed_out")

    return PhotoQualityVerdict(
        ok=not issues,
        issues=tuple(issues),
        width=width,
        height=height,
    )


def _extract_artisan_id(artisan: Any) -> UUID:
    raw = artisan.get("id") if isinstance(artisan, Mapping) else getattr(artisan, "id", None)
    if raw is None:
        raise ValueError("Artisan object missing id")
    return raw if isinstance(raw, UUID) else UUID(str(raw))


def _verify_photo_sha256(raw_bytes: bytes, expected_sha256: str) -> bool:
    if not _SHA256_RE.fullmatch(expected_sha256):
        return False
    actual = hashlib.sha256(raw_bytes).hexdigest().lower()
    return hmac.compare_digest(actual, expected_sha256)


def _is_photo_checked(photo: Mapping[str, Any], expected_sha256: str) -> bool:
    quality = photo.get("quality")
    if not isinstance(quality, Mapping):
        return False
    return (
        isinstance(quality.get("ok"), bool)
        and str(quality.get("sha256") or "").strip().lower() == expected_sha256
    )


def _normalize_attribute_name(raw: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", raw.strip().lower()).strip("_")
    return cleaned


def _parse_existing_claims(
    raw_claims: Any,
    raw_attributes: Any,
) -> list[Claim]:
    parsed: list[Claim] = []
    seen_attrs: set[str] = set()
    if isinstance(raw_claims, Sequence) and not isinstance(raw_claims, str | bytes):
        for item in raw_claims:
            if not isinstance(item, Mapping):
                continue
            attr = str(item.get("attribute") or "").strip()
            val = str(item.get("value") or "").strip()
            ev_raw = item.get("evidence")
            if isinstance(ev_raw, Sequence) and not isinstance(ev_raw, str | bytes):
                evidence = tuple(str(e) for e in ev_raw)
            else:
                evidence = ()
            parsed.append(Claim(attribute=attr, value=val, evidence=evidence))
            if attr:
                seen_attrs.add(attr)

    if isinstance(raw_attributes, Mapping):
        for raw_key, raw_val in raw_attributes.items():
            attr = str(raw_key).strip()
            if not attr or attr in seen_attrs:
                continue
            parsed.append(Claim(attribute=attr, value=str(raw_val), evidence=()))
    return parsed


def _merge_claims(existing: list[Claim], additions: Sequence[Claim]) -> list[Claim]:
    claims = list(existing)
    for new_claim in additions:
        new_has_evidence = truth_lock.check([new_claim]).passed
        if not new_has_evidence:
            claims.append(new_claim)
            continue

        updated: list[Claim] = []
        merged = False
        for old in claims:
            if old.attribute != new_claim.attribute:
                updated.append(old)
                continue
            old_has_evidence = truth_lock.check([old]).passed
            if not old_has_evidence:
                continue
            if old.value == new_claim.value:
                combined_ev = tuple(dict.fromkeys((*old.evidence, *new_claim.evidence)))
                updated.append(
                    Claim(attribute=old.attribute, value=old.value, evidence=combined_ev)
                )
                merged = True
            else:
                updated.append(new_claim)
                merged = True
        if not merged:
            updated.append(new_claim)
        claims = updated
    return claims


def _claims_to_json(claims: Sequence[Claim]) -> list[dict[str, Any]]:
    return [
        {
            "attribute": claim.attribute,
            "value": claim.value,
            "evidence": list(claim.evidence),
        }
        for claim in claims
    ]


def _verified_attributes(
    claims: Sequence[Claim],
    blocked: tuple[Claim, ...],
) -> dict[str, str]:
    blocked_set = set(blocked)
    attrs: dict[str, str] = {}
    for claim in claims:
        if claim in blocked_set:
            continue
        if claim.attribute and claim.value:
            attrs[claim.attribute] = claim.value
    return attrs


def _retake_instruction_en(issues: Sequence[str]) -> str:
    unique_issues = list(dict.fromkeys(issues))
    reasons = [_ISSUE_RETAKE_HINTS[i] for i in unique_issues if i in _ISSUE_RETAKE_HINTS]
    if not reasons:
        return "Please retake a clear, well-lit photo of the piece."
    joined = " and ".join(reasons[:2])
    return f"Please retake the photo: {joined}."


async def _compose_reply(
    ctx: Ctx,
    *,
    instruction: str,
    fallback_en: str,
) -> tuple[str | None, str, bool]:
    if ctx.llm is None:
        return None, fallback_en, False
    try:
        text = await ctx.llm.complete_text(
            system=DARPAN_REPLY_SYSTEM_PROMPT,
            user=DARPAN_REPLY_USER_TEMPLATE.format(
                locale=ctx.locale,
                instruction=instruction,
            ),
            temperature=0.3,
            max_tokens=200,
        )
        cleaned = text.strip()
        if not cleaned:
            return None, fallback_en, False
        return cleaned, fallback_en, True
    except Exception:
        return None, fallback_en, False


def _refusal(
    reply_en: str,
    *,
    reply_native: str | None = None,
    needs: NeedsKind | None = None,
    reason: str,
) -> AgentResult:
    return AgentResult(
        reply_native=reply_native,
        reply_en=reply_en,
        piece_updates={},
        proposal=None,
        needs=needs,
        metadata={"reason": reason},
    )


class DarpanAgent:
    """Photo quality coach, sha256 verifier, and Truth-Lock attribute agent."""

    name = "darpan"

    def __init__(
        self,
        storage: Storage | None,
        *,
        max_photo_bytes: int = DEFAULT_MAX_PHOTO_BYTES,
    ) -> None:
        self._storage = storage
        self._max_photo_bytes = max_photo_bytes

    async def handle(self, ctx: Ctx, intent: Intent, utterance: str) -> AgentResult:
        """Verify and inspect new photos, extract evidenced claims, and gate PHOTOS_OK."""
        if intent is not Intent.PHOTOS:
            return _refusal(
                "Darpan can only help with product photos.",
                reason="wrong_intent",
            )

        if ctx.llm is None:
            return _refusal(
                "The language service is temporarily unavailable, so no photo details were saved. "
                "Please try again shortly.",
                reason="llm_unavailable",
            )

        if ctx.piece is None:
            msg = "Please select or create a piece first before checking photos."
            reply_native, _, ok = await _compose_reply(ctx, instruction=msg, fallback_en=msg)
            return _refusal(msg, reply_native=reply_native if ok else None, reason="no_piece")

        artisan_id = _extract_artisan_id(ctx.artisan)
        piece_id = UUID(str(ctx.piece["id"]))
        stage = str(ctx.piece.get("stage") or "DRAFT")
        if stage not in _ALLOWED_PHOTO_STAGES:
            msg = f"Photos cannot be updated while the piece is in {stage}."
            reply_native, _, ok = await _compose_reply(ctx, instruction=msg, fallback_en=msg)
            return _refusal(
                msg,
                reply_native=reply_native if ok else None,
                reason="stage_not_allowed",
            )

        photo_inspection = await self._inspect_photos(artisan_id, ctx.piece)
        if isinstance(photo_inspection, str):
            msg = self._refusal_message_for(photo_inspection)
            reply_native, _, ok = await _compose_reply(ctx, instruction=msg, fallback_en=msg)
            return _refusal(
                msg,
                reply_native=reply_native if ok else None,
                reason=photo_inspection,
            )

        updated_photos, photos_changed, new_failed_issues, checked_count = photo_inspection

        extracted_claims, extract_ok = await self._extract_transcript_claims(ctx, utterance)
        if not extract_ok:
            return _refusal(
                "I could not process your photo details right now, so no changes were saved. "
                "Please try again.",
                reason="llm_extract_failed",
            )

        existing_claims = _parse_existing_claims(
            ctx.piece.get("claims"),
            ctx.piece.get("attributes"),
        )
        all_claims = _merge_claims(existing_claims, extracted_claims)
        tl_result = truth_lock.check(all_claims)
        verified_attrs = _verified_attributes(all_claims, tl_result.blocked)
        claims_json = _claims_to_json(all_claims)

        has_passing_photo = any(
            isinstance(p.get("quality"), Mapping) and p["quality"].get("ok") is True
            for p in updated_photos
        )
        should_advance = stage == "DRAFT" and has_passing_photo and tl_result.passed

        needs, reply_en = self._build_reply_en(
            updated_photos=updated_photos,
            has_passing_photo=has_passing_photo,
            new_failed_issues=new_failed_issues,
            tl_result=tl_result,
            should_advance=should_advance,
            verified_attrs=verified_attrs,
        )

        reply_native, _, reply_ok = await _compose_reply(
            ctx,
            instruction=reply_en,
            fallback_en=reply_en,
        )
        if not reply_ok:
            return _refusal(
                "I could not reply in your language right now, so no changes were saved. "
                "Please try again.",
                reason="llm_reply_failed",
            )

        updates = self._build_updates(
            piece=ctx.piece,
            updated_photos=updated_photos,
            photos_changed=photos_changed,
            claims_json=claims_json,
            verified_attrs=verified_attrs,
            truth_lock_passed=tl_result.passed,
        )

        if ctx.conn is not None:
            if updates:
                pieces.update_fields(ctx.conn, artisan_id, piece_id, **updates)
            if should_advance:
                pieces.set_stage_unapproved(ctx.conn, artisan_id, piece_id, "PHOTOS_OK")

        return AgentResult(
            reply_native=reply_native,
            reply_en=reply_en,
            piece_updates=updates,
            proposal=None,
            needs=needs,
            metadata={
                "photos_checked": checked_count,
                "photos_passed": sum(
                    1
                    for p in updated_photos
                    if isinstance(p.get("quality"), Mapping) and p["quality"].get("ok") is True
                ),
                "truth_lock_passed": tl_result.passed,
                "stage_after": "PHOTOS_OK" if should_advance else stage,
            },
        )

    async def _inspect_photos(
        self,
        artisan_id: UUID,
        piece: Mapping[str, Any],
    ) -> tuple[list[dict[str, Any]], bool, list[str], int] | str:
        raw_photos = piece.get("photos") or []
        photos = [copy.deepcopy(dict(item)) for item in raw_photos if isinstance(item, Mapping)]
        if not photos:
            return photos, False, [], 0

        new_indices: list[tuple[int, str, str]] = []
        for idx, photo in enumerate(photos):
            key = str(photo.get("key") or "").strip()
            expected_sha = str(photo.get("sha256") or "").strip().lower()
            if not key or not _SHA256_RE.fullmatch(expected_sha):
                return "invalid_photo_metadata"
            try:
                validate_artisan_key(artisan_id, key)
            except StorageError:
                return "invalid_photo_key"
            if not _is_photo_checked(photo, expected_sha):
                new_indices.append((idx, key, expected_sha))

        if not new_indices:
            return photos, False, [], 0
        if self._storage is None:
            return "storage_unavailable"

        new_failed_issues: list[str] = []
        for idx, key, expected_sha in new_indices:
            try:
                raw_bytes = await self._storage.get_bytes(artisan_id, key)
            except Exception:
                return "storage_read_failed"

            if not raw_bytes or len(raw_bytes) > self._max_photo_bytes:
                return "invalid_photo_size"
            if not _verify_photo_sha256(raw_bytes, expected_sha):
                return "sha256_mismatch"

            verdict = assess_photo_quality(raw_bytes)
            photos[idx]["quality"] = {
                "ok": verdict.ok,
                "issues": list(verdict.issues),
                "width": verdict.width,
                "height": verdict.height,
                "sha256": expected_sha,
            }
            if not verdict.ok:
                new_failed_issues.extend(verdict.issues)

        return photos, True, new_failed_issues, len(new_indices)

    async def _extract_transcript_claims(
        self,
        ctx: Ctx,
        utterance: str,
    ) -> tuple[list[Claim], bool]:
        cleaned = utterance.strip()
        if not cleaned or ctx.llm is None:
            return [], True

        try:
            raw_res = await ctx.llm.complete_json(
                system=DARPAN_EXTRACT_SYSTEM_PROMPT,
                user=DARPAN_EXTRACT_USER_TEMPLATE.format(
                    locale=ctx.locale,
                    utterance=cleaned,
                ),
                schema=ExtractedAttributes,
                temperature=0.0,
                max_tokens=400,
            )
            parsed = (
                raw_res
                if isinstance(raw_res, ExtractedAttributes)
                else ExtractedAttributes.model_validate(raw_res)
            )
        except Exception:
            return [], False

        evidence = (f"transcript:{ctx.turn_id}",) if ctx.turn_id is not None else ()
        extracted: list[Claim] = []
        for item in parsed.attributes:
            attr = _normalize_attribute_name(item.attribute)
            val = item.value.strip()
            if not attr or not val or not grounded_in_utterance(attr, val, cleaned):
                continue
            extracted.append(Claim(attribute=attr, value=val, evidence=evidence))
        return extracted, True

    def _build_updates(
        self,
        *,
        piece: Mapping[str, Any],
        updated_photos: list[dict[str, Any]],
        photos_changed: bool,
        claims_json: list[dict[str, Any]],
        verified_attrs: dict[str, str],
        truth_lock_passed: bool,
    ) -> dict[str, Any]:
        updates: dict[str, Any] = {}
        if photos_changed:
            updates["photos"] = updated_photos

        existing_claims = list(piece.get("claims") or [])
        existing_attrs = dict(piece.get("attributes") or {})
        existing_tl = bool(piece.get("truth_lock_passed", False))
        if (
            photos_changed
            or claims_json != existing_claims
            or verified_attrs != existing_attrs
            or truth_lock_passed != existing_tl
        ):
            updates["claims"] = claims_json
            updates["attributes"] = verified_attrs
            updates["truth_lock_passed"] = truth_lock_passed
        return updates

    def _build_reply_en(
        self,
        *,
        updated_photos: list[dict[str, Any]],
        has_passing_photo: bool,
        new_failed_issues: list[str],
        tl_result: truth_lock.TruthLockResult,
        should_advance: bool,
        verified_attrs: dict[str, str],
    ) -> tuple[NeedsKind | None, str]:
        if new_failed_issues:
            return "photo_retake", _retake_instruction_en(new_failed_issues)

        if not updated_photos:
            if verified_attrs:
                return (
                    None,
                    "I noted those product details. Please upload a clear photo of your piece.",
                )
            return None, "Please upload a clear photo of your piece so I can check it."

        if not has_passing_photo:
            prior_issues: list[str] = []
            for photo in updated_photos:
                quality = photo.get("quality")
                if isinstance(quality, Mapping):
                    prior_issues.extend(str(i) for i in (quality.get("issues") or []))
            return "photo_retake", _retake_instruction_en(prior_issues)

        if not tl_result.passed:
            blocked_names = ", ".join(
                dict.fromkeys(c.attribute for c in tl_result.blocked if c.attribute)
            )
            if blocked_names:
                return (
                    None,
                    f"Your photo looks clear. Please confirm {blocked_names} in your own words "
                    "so we can verify every detail.",
                )
            return (
                None,
                "Your photo looks clear. Please tell me one detail about this piece "
                "so we can verify it.",
            )

        if should_advance:
            return (
                None,
                "Your photo looks clear and all details are verified. "
                "You can tell me the story or set a price next.",
            )
        return None, "Your photo looks clear and the piece details are updated."

    @staticmethod
    def _refusal_message_for(reason: str) -> str:
        messages = {
            "sha256_mismatch": (
                "Photo verification failed because the file checksum did not match, "
                "so no changes were saved. Please re-upload the photo."
            ),
            "storage_unavailable": (
                "Photo storage is temporarily unavailable, so I could not check your photo."
            ),
            "storage_read_failed": (
                "I could not load the uploaded photo from storage, so no changes were saved. "
                "Please upload it again."
            ),
            "invalid_photo_key": (
                "That photo key is not valid for your piece, so no changes were saved."
            ),
            "invalid_photo_metadata": (
                "Photo verification failed due to missing photo details, so no changes were saved."
            ),
            "invalid_photo_size": (
                "The photo size is invalid, so no changes were saved. Please upload a valid photo."
            ),
        }
        return messages.get(
            reason,
            "I could not verify that photo, so no changes were saved.",
        )


def register(
    registry: AgentRegistry,
    *,
    storage: Storage | None = None,
    settings: Settings | None = None,
) -> None:
    """Register DarpanAgent for Intent.PHOTOS."""
    max_bytes = settings.max_photo_bytes if settings is not None else DEFAULT_MAX_PHOTO_BYTES
    registry.register(Intent.PHOTOS, DarpanAgent(storage, max_photo_bytes=max_bytes))
