"""GcsStore — the BlobStore adapter over google-cloud-storage.

The storage.Client is SYNCHRONOUS → every call runs in `asyncio.to_thread`.
Uploads/downloads stream from/to disk (`upload_from_filename` /
`download_to_filename`) so a 1 GB ultrasound video never loads into memory.
Retries use the SDK-native `DEFAULT_RETRY` (uploads retry by default in v3),
consistent with the genai client's native HTTP retry — NOT `@stamina.retry`
(Clarify D4). Never logs bytes.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import structlog
from google.api_core.exceptions import PreconditionFailed
from google.cloud.storage.retry import DEFAULT_RETRY

if TYPE_CHECKING:
    from pathlib import Path

    from google.cloud import storage

logger = structlog.get_logger(__name__)


class GcsStore:
    __slots__ = ("_bucket", "_client")

    def __init__(self, client: storage.Client, bucket: str) -> None:
        self._client = client
        self._bucket = bucket

    async def put_file(self, path: Path, *, key: str, mime: str) -> str:
        def _put() -> str:
            blob = self._client.bucket(self._bucket).blob(key)
            blob.upload_from_filename(str(path), content_type=mime, retry=DEFAULT_RETRY)
            return f"gs://{self._bucket}/{key}"

        uri = await asyncio.to_thread(_put)
        logger.info("gcs_put", bucket=self._bucket, key=key, mime=mime)
        return uri

    async def list_keys(self, *, prefix: str) -> list[tuple[str, int]]:
        def _list() -> list[tuple[str, int]]:
            blobs = self._client.list_blobs(
                self._bucket,
                prefix=prefix,
                fields="items(name,generation),nextPageToken",
                page_size=1000,
            )
            return [(b.name, int(b.generation or 0)) for b in blobs]

        keys = await asyncio.to_thread(_list)
        logger.info("gcs_list", bucket=self._bucket, prefix=prefix, count=len(keys))
        return keys

    async def delete_key(self, key: str, *, generation: int) -> bool:
        def _delete() -> bool:
            blob = self._client.bucket(self._bucket).blob(key)
            try:
                blob.delete(if_generation_match=generation)
            except PreconditionFailed:
                # 412 — concurrently re-written; the object survives.
                return False
            return True

        deleted = await asyncio.to_thread(_delete)
        logger.info("gcs_delete", bucket=self._bucket, key=key, deleted=deleted)
        return deleted

    async def download(self, gs_uri: str, dest: Path) -> None:
        bucket, _, key = gs_uri.removeprefix("gs://").partition("/")

        def _get() -> None:
            self._client.bucket(bucket).blob(key).download_to_filename(
                str(dest), retry=DEFAULT_RETRY
            )

        await asyncio.to_thread(_get)
        logger.info("gcs_download", bucket=bucket, key=key)
