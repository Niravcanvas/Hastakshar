from __future__ import annotations

import asyncio
from typing import Any
from uuid import UUID

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings
from app.services.errors import StorageError
from app.services.storage.base import ObjectInfo, PresignedPut, validate_artisan_key


def _is_not_found(exc: ClientError) -> bool:
    code = str(exc.response.get("Error", {}).get("Code", ""))
    status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
    return code in {"404", "NoSuchKey", "NotFound"} or status == 404


def build_s3_client(settings: Settings) -> Any:
    """Create the default boto3 S3 client from settings."""
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint or None,
        aws_access_key_id=settings.s3_access_key or None,
        aws_secret_access_key=settings.s3_secret_key or None,
        region_name=settings.s3_region or "us-east-1",
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


class S3Storage:
    """S3-compatible object storage using boto3 via asyncio.to_thread."""

    def __init__(self, settings: Settings, client: Any | None = None) -> None:
        self._bucket = settings.s3_bucket.strip()
        self._client = client if client is not None else build_s3_client(settings)

    def _ensure_bucket(self) -> str:
        if not self._bucket:
            raise StorageError("S3_BUCKET is not configured")
        return self._bucket

    def presign_put(
        self,
        artisan_id: UUID | str,
        key: str,
        *,
        content_type: str,
        max_bytes: int,
        expires: int = 300,
    ) -> PresignedPut:
        """Create a presigned PUT URL binding Content-Type via signed headers.

        Enforce max_bytes after upload by calling head() and verifying ObjectInfo.size.
        """
        bucket = self._ensure_bucket()
        validated_key = validate_artisan_key(artisan_id, key)
        clean_type = content_type.strip()
        if not clean_type:
            raise StorageError("content_type must not be empty")
        if max_bytes <= 0:
            raise StorageError("max_bytes must be positive")
        if expires <= 0:
            raise StorageError("expires must be positive")

        try:
            url = self._client.generate_presigned_url(
                "put_object",
                Params={
                    "Bucket": bucket,
                    "Key": validated_key,
                    "ContentType": clean_type,
                },
                ExpiresIn=expires,
                HttpMethod="PUT",
            )
        except (ClientError, BotoCoreError) as exc:
            raise StorageError("Failed to generate presigned PUT URL") from exc

        return PresignedPut(
            url=str(url),
            method="PUT",
            headers={"Content-Type": clean_type},
            key=validated_key,
            max_bytes=max_bytes,
            expires_in=expires,
        )

    def presign_get(
        self,
        artisan_id: UUID | str,
        key: str,
        *,
        expires: int = 300,
    ) -> str:
        """Create a presigned GET URL for an artisan-scoped object key."""
        bucket = self._ensure_bucket()
        validated_key = validate_artisan_key(artisan_id, key)
        if expires <= 0:
            raise StorageError("expires must be positive")

        try:
            url = self._client.generate_presigned_url(
                "get_object",
                Params={"Bucket": bucket, "Key": validated_key},
                ExpiresIn=expires,
                HttpMethod="GET",
            )
        except (ClientError, BotoCoreError) as exc:
            raise StorageError("Failed to generate presigned GET URL") from exc
        return str(url)

    def _head_sync(self, bucket: str, key: str) -> ObjectInfo | None:
        try:
            resp = self._client.head_object(Bucket=bucket, Key=key)
        except ClientError as exc:
            if _is_not_found(exc):
                return None
            raise StorageError("Failed to inspect object metadata") from exc
        except BotoCoreError as exc:
            raise StorageError("Failed to inspect object metadata") from exc

        raw_etag = resp.get("ETag")
        etag = raw_etag.strip('"') if isinstance(raw_etag, str) else None
        raw_ct = resp.get("ContentType")
        return ObjectInfo(
            size=int(resp.get("ContentLength", 0)),
            content_type=str(raw_ct) if raw_ct is not None else None,
            etag=etag,
        )

    async def head(self, artisan_id: UUID | str, key: str) -> ObjectInfo | None:
        """Fetch object metadata for key, or None if missing."""
        bucket = self._ensure_bucket()
        validated_key = validate_artisan_key(artisan_id, key)
        return await asyncio.to_thread(self._head_sync, bucket, validated_key)

    def _put_bytes_sync(self, bucket: str, key: str, data: bytes, content_type: str) -> None:
        try:
            self._client.put_object(
                Bucket=bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
            )
        except (ClientError, BotoCoreError) as exc:
            raise StorageError("Failed to upload object bytes") from exc

    async def put_bytes(
        self,
        artisan_id: UUID | str,
        key: str,
        data: bytes,
        *,
        content_type: str,
    ) -> None:
        """Upload raw bytes to an artisan-scoped storage key."""
        bucket = self._ensure_bucket()
        validated_key = validate_artisan_key(artisan_id, key)
        clean_type = content_type.strip()
        if not clean_type:
            raise StorageError("content_type must not be empty")
        await asyncio.to_thread(self._put_bytes_sync, bucket, validated_key, data, clean_type)

    def _get_bytes_sync(self, bucket: str, key: str) -> bytes:
        try:
            resp = self._client.get_object(Bucket=bucket, Key=key)
            body = resp["Body"]
            data = body.read()
        except (ClientError, BotoCoreError, KeyError, OSError) as exc:
            raise StorageError("Failed to download object bytes") from exc
        if not isinstance(data, (bytes, bytearray)):
            raise StorageError("Unexpected object body type")
        return bytes(data)

    async def get_bytes(self, artisan_id: UUID | str, key: str) -> bytes:
        """Download raw bytes from an artisan-scoped storage key."""
        bucket = self._ensure_bucket()
        validated_key = validate_artisan_key(artisan_id, key)
        return await asyncio.to_thread(self._get_bytes_sync, bucket, validated_key)
