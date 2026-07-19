"""FilesRepository — asyncpg CRUD for call_bot.files.

No `@stamina.retry`: the asyncpg Pool handles reconnection (error-handling.md §4).
`content_hash` is a dedup LOOKUP, never unique — `insert` always writes a NEW
row (one per occurrence). `by_telegram_file_id` returns the LATEST row, which is
how `read_file` resolves a FileRef from `ctx.file_id` (1a §4.1 / D1).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

from libs.files.model import FileRecord, file_record_from_row
from libs.models.enums import FileCategory, FileSource

if TYPE_CHECKING:
    import asyncpg

logger = structlog.get_logger(__name__)


class FilesRepository:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def insert(  # noqa: PLR0913
        self,
        *,
        contact_id: int | None,
        category: FileCategory,
        telegram_file_id: str | None,
        content_hash: str,
        mime: str | None,
        size_bytes: int | None,
        source: FileSource,
        created_by: int | None,
        gs_uri: str | None = None,
    ) -> FileRecord:
        row = await self._pool.fetchrow(
            """
            INSERT INTO call_bot.files
                (contact_id, category, telegram_file_id, gs_uri, content_hash,
                 mime, size_bytes, source, created_by)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            RETURNING *
            """,
            contact_id,
            category.value,
            telegram_file_id,
            gs_uri,
            content_hash,
            mime,
            size_bytes,
            source.value,
            created_by,
        )
        assert row is not None  # INSERT ... RETURNING always yields a row
        record = file_record_from_row(row)
        logger.info(
            "file_row_inserted",
            file_id=record.id,
            contact_id=contact_id,
            source=source,
            telegram_file_id=telegram_file_id,
        )
        return record

    async def set_category(self, file_id: int, category: FileCategory) -> None:
        await self._pool.execute(
            "UPDATE call_bot.files SET category = $2 WHERE id = $1",
            file_id,
            category.value,
        )

    async def category_by_hash(self, content_hash: str) -> FileCategory | None:
        """The newest NON-unclassified label of the same bytes (1d Task 18
        hash-dedup) — a re-sent file copies its label, no model call."""
        value = await self._pool.fetchval(
            """
            SELECT category FROM call_bot.files
            WHERE content_hash = $1 AND category <> $2
            ORDER BY id DESC
            LIMIT 1
            """,
            content_hash,
            FileCategory.UNCLASSIFIED.value,
        )
        return FileCategory(value) if value is not None else None

    async def telegram_ids_by_hash(
        self, content_hash: str, *, limit: int = 20
    ) -> list[str]:
        """Every telegram_file_id ever captured for these exact bytes, newest
        first (f8c row 26 known-file reuse). NULL-id rows are skipped — there is
        nothing to recognize a re-send by."""
        rows = await self._pool.fetch(
            """
            SELECT telegram_file_id FROM call_bot.files
            WHERE content_hash = $1 AND telegram_file_id IS NOT NULL
            ORDER BY id DESC
            LIMIT $2
            """,
            content_hash,
            limit,
        )
        return [r["telegram_file_id"] for r in rows]

    async def unuploaded(
        self, *, older_than_minutes: int, limit: int
    ) -> list[FileRecord]:
        """Rows whose GCS upload failed (gs_uri IS NULL) and are old enough
        that the in-flight capture cannot still be writing them (Task 20)."""
        rows = await self._pool.fetch(
            """
            SELECT * FROM call_bot.files
            WHERE gs_uri IS NULL
              AND telegram_file_id IS NOT NULL
              AND created_at < now() - make_interval(mins => $1)
            ORDER BY id
            LIMIT $2
            """,
            older_than_minutes,
            limit,
        )
        return [file_record_from_row(r) for r in rows]

    async def gs_uris_chunk(
        self, *, after_id: int, limit: int
    ) -> list[tuple[int, str]]:
        """Keyset page of (id, gs_uri) for the orphan sweep's DB set."""
        rows = await self._pool.fetch(
            """
            SELECT id, gs_uri FROM call_bot.files
            WHERE gs_uri IS NOT NULL AND id > $1
            ORDER BY id
            LIMIT $2
            """,
            after_id,
            limit,
        )
        return [(r["id"], r["gs_uri"]) for r in rows]

    async def set_gs_uri(self, file_id: int, gs_uri: str) -> None:
        await self._pool.execute(
            "UPDATE call_bot.files SET gs_uri = $2 WHERE id = $1",
            file_id,
            gs_uri,
        )

    async def by_id(self, file_id: int) -> FileRecord | None:
        """One files row by its primary key, or None (f8b §4.9: the deep-read
        of a captured bare doctor file resolves it by its files-row id)."""
        row = await self._pool.fetchrow(
            "SELECT * FROM call_bot.files WHERE id = $1", file_id
        )
        return file_record_from_row(row) if row is not None else None

    async def by_telegram_file_id(self, telegram_file_id: str) -> FileRecord | None:
        row = await self._pool.fetchrow(
            """
            SELECT * FROM call_bot.files
            WHERE telegram_file_id = $1
            ORDER BY id DESC
            LIMIT 1
            """,
            telegram_file_id,
        )
        return file_record_from_row(row) if row is not None else None
