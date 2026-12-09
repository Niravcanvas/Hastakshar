from __future__ import annotations

import hashlib
from uuid import uuid4

from tests.api.conftest import ApiHarness
from tests.fakes import seed_artisan_with_session


def test_piece_crud_and_cross_artisan_isolation(api_harness: ApiHarness) -> None:
    artisan_a, token_a = seed_artisan_with_session(api_harness.db, phone="+919800000001")
    _, token_b = seed_artisan_with_session(api_harness.db, phone="+919800000002")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    created = api_harness.client.post(
        "/api/v1/pieces",
        headers=headers_a,
        json={"title": "Sambalpuri Ikat Sari"},
    )
    assert created.status_code == 201
    piece_a = created.json()
    piece_id = piece_a["id"]
    assert piece_a["stage"] == "DRAFT"
    assert piece_a["truth_lock_passed"] is False
    assert piece_a["market_band"] is None

    # Artisan A sees it in GET /pieces and GET /pieces/{id}
    list_a = api_harness.client.get("/api/v1/pieces", headers=headers_a)
    assert list_a.status_code == 200
    assert [item["id"] for item in list_a.json()["items"]] == [piece_id]

    # Artisan B gets 404 on read and patch, and empty list
    read_b = api_harness.client.get(f"/api/v1/pieces/{piece_id}", headers=headers_b)
    assert read_b.status_code == 404
    patch_b = api_harness.client.patch(
        f"/api/v1/pieces/{piece_id}",
        headers=headers_b,
        json={"title": "Stolen"},
    )
    assert patch_b.status_code == 404
    assert patch_b.json()["error"]["code"] == "not_found"
    assert api_harness.client.get("/api/v1/pieces", headers=headers_b).json()["items"] == []

    # Verify SQL calls passed artisan_id
    assert any(artisan_a["id"] in (params or ()) for _, params in api_harness.conn.calls)


def test_patch_piece_rejects_stage_price_and_truth_lock(api_harness: ApiHarness) -> None:
    _, token = seed_artisan_with_session(api_harness.db, phone="+919800000003")
    headers = {"Authorization": f"Bearer {token}"}
    piece_id = api_harness.client.post(
        "/api/v1/pieces",
        headers=headers,
        json={"title": "Jamdani Stole"},
    ).json()["id"]

    for forbidden in (
        {"stage": "PUBLISHED"},
        {"price_inr": "2600"},
        {"truth_lock_passed": True},
        {"cost_floor_inr": "1200"},
    ):
        resp = api_harness.client.patch(
            f"/api/v1/pieces/{piece_id}",
            headers=headers,
            json=forbidden,
        )
        assert resp.status_code == 422
        assert resp.json()["error"]["code"] == "validation_error"

    allowed = api_harness.client.patch(
        f"/api/v1/pieces/{piece_id}",
        headers=headers,
        json={
            "title": "Updated Jamdani Stole",
            "attributes": {"weave": "jamdani"},
            "craft_terms": ["jamdani", "kargah"],
            "story_en": "Woven on pit loom",
        },
    )
    assert allowed.status_code == 200
    assert allowed.json()["title"] == "Updated Jamdani Stole"
    assert allowed.json()["stage"] == "DRAFT"


def test_photo_upload_validation_registration_and_signed_url(api_harness: ApiHarness) -> None:
    artisan, token = seed_artisan_with_session(api_harness.db, phone="+919800000004")
    _, other_token = seed_artisan_with_session(api_harness.db, phone="+919800000005")
    headers = {"Authorization": f"Bearer {token}"}
    other_headers = {"Authorization": f"Bearer {other_token}"}

    piece_id = api_harness.client.post(
        "/api/v1/pieces",
        headers=headers,
        json={"title": "Kantha Dupatta"},
    ).json()["id"]

    # Reject unsupported content type
    bad_type = api_harness.client.post(
        f"/api/v1/pieces/{piece_id}/photos/upload-url",
        headers=headers,
        json={
            "content_type": "image/svg+xml",
            "sha256": "a" * 64,
            "bytes": 1024,
        },
    )
    assert bad_type.status_code == 422
    assert bad_type.json()["error"]["code"] == "validation_error"

    # Reject oversize photo (> 8 MiB)
    oversize = api_harness.client.post(
        f"/api/v1/pieces/{piece_id}/photos/upload-url",
        headers=headers,
        json={
            "content_type": "image/jpeg",
            "sha256": "a" * 64,
            "bytes": 8 * 1024 * 1024 + 1,
        },
    )
    assert oversize.status_code == 422
    assert oversize.json()["error"]["code"] == "validation_error"

    # Reject other artisan requesting upload URL
    other_upload = api_harness.client.post(
        f"/api/v1/pieces/{piece_id}/photos/upload-url",
        headers=other_headers,
        json={"content_type": "image/jpeg", "sha256": "a" * 64, "bytes": 128},
    )
    assert other_upload.status_code == 404

    payload = b"\xff\xd8\xff\xe0fake-jpeg-bytes"
    digest = hashlib.sha256(payload).hexdigest()
    ok_url = api_harness.client.post(
        f"/api/v1/pieces/{piece_id}/photos/upload-url",
        headers=headers,
        json={"content_type": "image/jpeg", "sha256": digest, "bytes": len(payload)},
    )
    assert ok_url.status_code == 200
    photo_key = ok_url.json()["photo_key"]
    assert photo_key.startswith(f"artisans/{artisan['id']}/pieces/{piece_id}/")

    # Register before object is uploaded -> 404
    missing_obj = api_harness.client.post(
        f"/api/v1/pieces/{piece_id}/photos",
        headers=headers,
        json={"photo_key": photo_key, "sha256": digest},
    )
    assert missing_obj.status_code == 404

    # Simulate direct PUT to fake S3 storage
    api_harness.storage.objects[photo_key] = (payload, "image/jpeg")

    # Wrong sha256 -> 422
    wrong_hash = api_harness.client.post(
        f"/api/v1/pieces/{piece_id}/photos",
        headers=headers,
        json={"photo_key": photo_key, "sha256": "0" * 64},
    )
    assert wrong_hash.status_code == 422
    assert wrong_hash.json()["error"]["code"] == "validation_error"

    # Cross-artisan prefix key -> 403
    foreign_key = f"artisans/{uuid4()}/pieces/{piece_id}/fake.jpg"
    foreign_reg = api_harness.client.post(
        f"/api/v1/pieces/{piece_id}/photos",
        headers=headers,
        json={"photo_key": foreign_key, "sha256": digest},
    )
    assert foreign_reg.status_code == 403

    # Valid registration records key, sha256, and bytes
    reg = api_harness.client.post(
        f"/api/v1/pieces/{piece_id}/photos",
        headers=headers,
        json={"photo_key": photo_key, "sha256": digest},
    )
    assert reg.status_code == 200
    photos = reg.json()["photos"]
    assert photos == [{"key": photo_key, "sha256": digest, "bytes": len(payload)}]

    # Signed GET URL works for registered photo
    signed = api_harness.client.get(
        f"/api/v1/pieces/{piece_id}/photos/{photo_key}/url",
        headers=headers,
    )
    assert signed.status_code == 200
    assert signed.json()["url"].startswith("https://fake-s3.local/get/")
