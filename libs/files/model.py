"""The `call_bot.files` row (1a design §4.4). NOT the vision handle — that is
`libs.vision.reader.FileRef`. Do not conflate the two."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from libs.models.enums import FileCategory, FileSource

if TYPE_CHECKING:
    import asyncpg


@dataclass(frozen=True, slots=True)
class FileRecord:
    id: int
    contact_id: int | None
    category: FileCategory
    telegram_file_id: str | None
    gs_uri: str | None
    content_hash: str
    mime: str | None
    size_bytes: int | None
    source: FileSource
    created_by: int | None


def file_record_from_row(row: asyncpg.Record) -> FileRecord:
    return FileRecord(
        id=row["id"],
        contact_id=row["contact_id"],
        category=FileCategory(row["category"]),
        telegram_file_id=row["telegram_file_id"],
        gs_uri=row["gs_uri"],
        content_hash=row["content_hash"],
        mime=row["mime"],
        size_bytes=row["size_bytes"],
        source=FileSource(row["source"]),
        created_by=row["created_by"],
    )
