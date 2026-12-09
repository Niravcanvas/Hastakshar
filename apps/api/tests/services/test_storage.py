from __future__ import annotations

import inspect
import io
from typing import Any
from uuid import uuid4

import pytest
from botocore.exceptions import ClientError

from app.config import Settings
from app.services.storage import ObjectInfo, PresignedPut, S3Storage, StorageError, key_for
from tests.agents.fakes import FakeStorage as AgentFakeStorage
from tests.fakes import FakeStorage as ApiFakeStorage


class _StubS3Client:
    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], tuple[bytes, str]] = {}
        self.presign_calls: list[tuple[str, dict[str, Any], int, str]] = []
        self.raise_on_head: ClientError | None = None

    def generate_presigned_url(
        self,
        operation: str,
        *,
        Params: dict[str, Any],
        ExpiresIn: int,
        HttpMethod: str,
    ) -> str:
        self.presign_calls.append((operation, Params, ExpiresIn, HttpMethod))
        return f"https://storage.example/{Params['Bucket']}/{Params['Key']}?sig=ok"

    def put_object(self, *, Bucket: str, Key: str, Body: bytes, ContentType: str) -> None:
        self.objects[(Bucket, Key)] = (Body, ContentType)

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:
        if (Bucket, Key) not in self.objects:
            raise ClientError(
                {"Error": {"Code": "NoSuchKey", "Message": "Not found"}},
                "GetObject",
            )
        data, _ = self.objects[(Bucket, Key)]
        return {"Body": io.BytesIO(data)}

    def head_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:
        if self.raise_on_head is not None:
            raise self.raise_on_head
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
            "ETag": '"etag-123"',
        }


def _settings() -> Settings:
    return Settings(_env_file=None, s3_bucket="hastakshar-media")


def test_key_for_builds_scoped_keys_and_rejects_bad_segments() -> None:
    aid = uuid4()
    pid = uuid4()
    tid = uuid4()

    photo_key = key_for(aid, kind="piece", piece_id=pid, ext=".JPG")
    assert photo_key.startswith(f"artisans/{aid}/pieces/{pid}/")
    assert photo_key.endswith(".jpg")

    audio_key = key_for(aid, kind="audio", turn_id=tid, ext="webm")
    assert audio_key == f"artisans/{aid}/audio/{tid}.webm"

    with pytest.raises(StorageError):
        key_for("../other", kind="audio", turn_id=tid, ext="webm")
    with pytest.raises(StorageError):
        key_for(aid, kind="piece", piece_id=None, ext="jpg")
    with pytest.raises(StorageError):
        key_for(aid, kind="audio", turn_id=None, ext="webm")


async def test_s3_storage_refuses_keys_outside_artisan_prefix() -> None:
    aid1 = uuid4()
    aid2 = uuid4()
    pid = uuid4()
    stub = _StubS3Client()
    storage = S3Storage(_settings(), client=stub)

    bad_keys = [
        key_for(aid2, kind="piece", piece_id=pid, ext="jpg"),
        f"artisans/{aid1}/../{aid2}/pieces/{pid}/x.jpg",
        f"artisans/{aid1}extra/pieces/{pid}/x.jpg",
        f"/artisans/{aid1}/pieces/{pid}/x.jpg",
        f"artisans/{aid1}/",
        "other/prefix/file.jpg",
        "",
    ]
    for bad_key in bad_keys:
        with pytest.raises(StorageError):
            storage.presign_put(aid1, bad_key, content_type="image/jpeg", max_bytes=1024)
        with pytest.raises(StorageError):
            storage.presign_get(aid1, bad_key)
        with pytest.raises(StorageError):
            await storage.head(aid1, bad_key)
        with pytest.raises(StorageError):
            await storage.put_bytes(aid1, bad_key, b"data", content_type="image/jpeg")
        with pytest.raises(StorageError):
            await storage.get_bytes(aid1, bad_key)

    assert stub.presign_calls == []
    assert stub.objects == {}


async def test_s3_storage_presign_put_get_head_roundtrip() -> None:
    aid = uuid4()
    pid = uuid4()
    stub = _StubS3Client()
    storage = S3Storage(_settings(), client=stub)
    key = key_for(aid, kind="photo", piece_id=pid, ext="jpg")

    presigned = storage.presign_put(
        aid, key, content_type="image/jpeg", max_bytes=8388608, expires=120
    )
    assert isinstance(presigned, PresignedPut)
    assert presigned.method == "PUT"
    assert presigned.headers == {"Content-Type": "image/jpeg"}
    assert presigned.max_bytes == 8388608
    assert presigned.expires_in == 120
    assert stub.presign_calls[0][1]["ContentType"] == "image/jpeg"

    get_url = storage.presign_get(aid, key, expires=90)
    assert key in get_url

    assert await storage.head(aid, key) is None

    await storage.put_bytes(aid, key, b"jpeg-bytes", content_type="image/jpeg")
    info = await storage.head(aid, key)
    assert info == ObjectInfo(size=10, content_type="image/jpeg", etag="etag-123")
    assert await storage.get_bytes(aid, key) == b"jpeg-bytes"

    stub.raise_on_head = ClientError(
        {"Error": {"Code": "AccessDenied", "Message": "Forbidden"}},
        "HeadObject",
    )
    with pytest.raises(StorageError):
        await storage.head(aid, key)


async def test_fake_storages_match_s3_storage_signatures_and_scoping() -> None:
    methods = ("presign_put", "presign_get", "head", "put_bytes", "get_bytes")

    def _normalized_params(sig: inspect.Signature) -> list[tuple[str, Any, Any]]:
        return [
            (p.name, p.kind, p.default)
            for name, p in sig.parameters.items()
            if name != "self"
        ]

    for fake_cls in (ApiFakeStorage, AgentFakeStorage):
        fake = fake_cls()
        for name in methods:
            real_fn = getattr(S3Storage, name)
            fake_fn = getattr(fake_cls, name)
            assert inspect.iscoroutinefunction(fake_fn) is inspect.iscoroutinefunction(real_fn)
            assert _normalized_params(inspect.signature(fake_fn)) == _normalized_params(
                inspect.signature(real_fn)
            )

        aid1 = uuid4()
        aid2 = uuid4()
        foreign_key = key_for(aid2, kind="piece", piece_id=uuid4(), ext="jpg")
        with pytest.raises(StorageError):
            fake.presign_put(aid1, foreign_key, content_type="image/jpeg", max_bytes=1024)
        with pytest.raises(StorageError):
            fake.presign_get(aid1, foreign_key)
        with pytest.raises(StorageError):
            await fake.head(aid1, foreign_key)
        with pytest.raises(StorageError):
            await fake.put_bytes(aid1, foreign_key, b"x", content_type="image/jpeg")
        with pytest.raises(StorageError):
            await fake.get_bytes(aid1, foreign_key)
