"""GcsReconciler — the GCS self-healing pair (1d Task 20 / §D-4.15).

(a) Re-upload: `files` rows left with `gs_uri=NULL` after a GCS-upload
failure (crash/outage between capture's insert and `set_gs_uri`) are
re-downloaded from Telegram by `telegram_file_id` and re-uploaded — closing
the true "no-GCS → neither eye can read it" gap (1a F1). Per-row isolation:
one broken row never stops the batch; an expired Telegram file id is a
WARNING skip (the row stays the honest record).

(b) Orphan sweep: GCS objects whose key is in the bucket but in NO `files`
row, older than 24 h (age parsed from the capture key's epoch segment —
unparseable keys are kept, conservative), are deleted with a generation
guard (a 412 = concurrently re-written → survives). Deletes are free;
listing is one Class A call per 1000 objects.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

import structlog
from aiogram.exceptions import TelegramBadRequest

from libs.core.timezone import now_tashkent

if TYPE_CHECKING:
    from aiogram import Bot

    from libs.files.model import FileRecord
    from libs.files.repo import FilesRepository
    from libs.storage.blob import BlobStore

logger = structlog.get_logger(__name__)

_REUPLOAD_MIN_AGE_MINUTES = 15  # an in-flight capture cannot still hold it
_ORPHAN_MIN_AGE_SECONDS = 24 * 3600
_URI_CHUNK = 1000


def _key_epoch(key: str) -> int | None:
    """The capture key formula is `{env}/{prefix}/{epoch}_{file_id}.{ext}` —
    parse the epoch segment; None = unparseable (kept, conservative)."""
    name = key.rsplit("/", 1)[-1]
    epoch_part = name.split("_", 1)[0]
    try:
        return int(epoch_part)
    except ValueError:
        return None


class GcsReconciler:
    __slots__ = ("_blob", "_bot", "_env", "_repo")

    def __init__(
        self,
        *,
        bot: Bot,
        blob: BlobStore,
        repo: FilesRepository,
        env: str,
    ) -> None:
        self._bot = bot
        self._blob = blob
        self._repo = repo
        self._env = env

    async def reupload_once(self, *, limit: int = 20) -> int:
        logger.info("gcs_reupload_started")
        rows = await self._repo.unuploaded(
            older_than_minutes=_REUPLOAD_MIN_AGE_MINUTES, limit=limit
        )
        healed = 0
        for row in rows:
            try:
                healed += await self._reupload_row(row)
            except Exception:
                # Per-row isolation — one broken row never stops the batch.
                logger.exception("gcs_reupload_row_failed", file_row_id=row.id)
        logger.info("gcs_reupload_completed", count=healed, seen=len(rows))
        return healed

    async def _reupload_row(self, row: FileRecord) -> int:
        assert row.telegram_file_id is not None  # filtered by the query
        try:
            file = await self._bot.get_file(row.telegram_file_id)
        except TelegramBadRequest as exc:
            # Expired/unknown Telegram file id — the row stays the honest
            # record of the capture; nothing more to heal.
            logger.warning(
                "gcs_reupload_file_gone", file_row_id=row.id, error=str(exc)
            )
            return 0
        scratch = Path(tempfile.gettempdir()) / f"gcs_reupload_{uuid4().hex}"
        try:
            await self._bot.download(file, destination=str(scratch))
            mime = row.mime or "application/octet-stream"
            prefix = (
                f"contact_{row.contact_id}"
                if row.contact_id is not None
                else "contact_unassigned"
            )
            ts = int(now_tashkent().timestamp())
            ext = (row.telegram_file_id and mime.rsplit("/", 1)[-1]) or "bin"
            key = f"{self._env}/{prefix}/{ts}_{row.telegram_file_id}.{ext}"
            gs_uri = await self._blob.put_file(scratch, key=key, mime=mime)
            await self._repo.set_gs_uri(row.id, gs_uri)
        finally:
            scratch.unlink(missing_ok=True)
        return 1

    async def sweep_orphans_once(self) -> int:
        logger.info("gcs_orphan_sweep_started", env=self._env)
        keys = await self._blob.list_keys(prefix=f"{self._env}/")
        known = await self._known_keys()
        now_ts = int(now_tashkent().timestamp())
        deleted = 0
        for key, generation in keys:
            if key in known:
                continue
            epoch = _key_epoch(key)
            if epoch is None or now_ts - epoch < _ORPHAN_MIN_AGE_SECONDS:
                continue  # unparseable or too young — conservative keep
            if await self._blob.delete_key(key, generation=generation):
                deleted += 1
        logger.info(
            "gcs_orphan_sweep_completed",
            env=self._env,
            listed=len(keys),
            deleted=deleted,
        )
        return deleted

    async def _known_keys(self) -> set[str]:
        # Paged into a set — the bucket is young/small (§D-4.15 scale note).
        known: set[str] = set()
        after_id = 0
        while True:
            chunk = await self._repo.gs_uris_chunk(
                after_id=after_id, limit=_URI_CHUNK
            )
            if not chunk:
                return known
            for row_id, uri in chunk:
                after_id = max(after_id, row_id)
                # gs://<bucket>/<key> → <key>
                known.add(uri.removeprefix("gs://").partition("/")[2])
