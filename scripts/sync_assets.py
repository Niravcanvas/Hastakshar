"""Upload content-hashed static web assets from apps/web/public to Cloudflare R2."""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "apps" / "web" / "public"
MANIFEST_PATH = REPO_ROOT / "apps" / "web" / "src" / "lib" / "asset-manifest.json"
CACHE_CONTROL = "public, max-age=31536000, immutable"

_CONTENT_TYPES: dict[str, str] = {
    ".svg": "image/svg+xml",
    ".mp4": "video/mp4",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".md": "text/markdown; charset=utf-8",
}


def guess_content_type(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in _CONTENT_TYPES:
        return _CONTENT_TYPES[ext]
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "application/octet-stream"


def load_manifest(manifest_path: Path = MANIFEST_PATH) -> dict[str, str]:
    with manifest_path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError("Asset manifest must be a JSON object")
    return {str(k): str(v) for k, v in data.items()}


def _object_exists(client: Any, bucket: str, key: str) -> bool:
    from botocore.exceptions import ClientError

    try:
        client.head_object(Bucket=bucket, Key=key)
        return True
    except ClientError as exc:
        code = str(exc.response.get("Error", {}).get("Code", ""))
        status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        if code in {"404", "NoSuchKey", "NotFound"} or status == 404:
            return False
        raise


def sync_assets(*, dry_run: bool = False) -> int:
    manifest = load_manifest()
    if dry_run:
        for public_path, key in manifest.items():
            local_path = PUBLIC_DIR / public_path.lstrip("/")
            if not local_path.is_file():
                print(f"Missing asset file: {local_path}", file=sys.stderr)
                return 1
            ctype = guess_content_type(local_path)
            size = local_path.stat().st_size
            print(f"[dry-run] upload {key} ({ctype}, {size} bytes)")
        print(f"[dry-run] {len(manifest)} asset(s) checked")
        return 0

    required = ("R2_ENDPOINT", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_ASSETS_BUCKET")
    missing = [name for name in required if not os.environ.get(name, "").strip()]
    if missing:
        print(f"Missing required environment variable(s): {', '.join(missing)}", file=sys.stderr)
        return 1

    import boto3

    bucket = os.environ["R2_ASSETS_BUCKET"].strip()
    client = boto3.client(
        "s3",
        endpoint_url=os.environ["R2_ENDPOINT"].strip(),
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"].strip(),
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"].strip(),
        region_name="auto",
    )

    uploaded = 0
    skipped = 0
    for public_path, key in manifest.items():
        local_path = PUBLIC_DIR / public_path.lstrip("/")
        if not local_path.is_file():
            print(f"Missing asset file: {local_path}", file=sys.stderr)
            return 1
        if _object_exists(client, bucket, key):
            print(f"skip {key} (already exists)")
            skipped += 1
            continue
        ctype = guess_content_type(local_path)
        client.upload_file(
            str(local_path),
            bucket,
            key,
            ExtraArgs={"CacheControl": CACHE_CONTROL, "ContentType": ctype},
        )
        print(f"upload {key} ({ctype})")
        uploaded += 1

    print(f"Done: {uploaded} uploaded, {skipped} skipped")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sync hashed web assets to Cloudflare R2.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate manifest and print planned uploads without credentials or network.",
    )
    args = parser.parse_args(argv)
    return sync_assets(dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
