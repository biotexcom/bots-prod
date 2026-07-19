"""FilesRepository — insert / set_gs_uri / latest-by-file_id (real PG)."""

import asyncpg
import pytest

from libs.files.repo import FilesRepository
from libs.models.enums import FileCategory, FileSource
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]


async def test_insert_then_lookup_latest_by_file_id(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    contact = await create_test_contact_pg(test_pool)
    repo = FilesRepository(test_pool)
    rec = await repo.insert(
        contact_id=contact.id,
        category=FileCategory.UNCLASSIFIED,
        telegram_file_id="F1",
        content_hash="h",
        mime="application/pdf",
        size_bytes=10,
        source=FileSource.LAB,
        created_by=42,
    )
    assert rec.id > 0
    assert rec.gs_uri is None
    await repo.set_gs_uri(rec.id, "gs://b/k")
    got = await repo.by_telegram_file_id("F1")
    assert got is not None
    assert got.gs_uri == "gs://b/k"
    assert got.contact_id == contact.id


async def test_by_id_returns_row_or_none(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # f8b row 18: the captured bare file is deep-read BY its files-row id.
    contact = await create_test_contact_pg(test_pool)
    repo = FilesRepository(test_pool)
    rec = await repo.insert(
        contact_id=contact.id,
        category=FileCategory.ANALYSIS_FORM,
        telegram_file_id="BYID",
        content_hash="h2",
        mime="application/pdf",
        size_bytes=10,
        source=FileSource.DOCTOR,
        created_by=42,
    )
    got = await repo.by_id(rec.id)
    assert got is not None
    assert got.id == rec.id
    assert got.telegram_file_id == "BYID"
    assert got.contact_id == contact.id
    assert await repo.by_id(rec.id + 10_000) is None


async def test_duplicate_hash_is_a_second_row(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    repo = FilesRepository(test_pool)
    a = await repo.insert(
        contact_id=None,
        category=FileCategory.UNCLASSIFIED,
        telegram_file_id="A",
        content_hash="dup",
        mime=None,
        size_bytes=1,
        source=FileSource.LAB,
        created_by=1,
    )
    b = await repo.insert(
        contact_id=None,
        category=FileCategory.UNCLASSIFIED,
        telegram_file_id="B",
        content_hash="dup",
        mime=None,
        size_bytes=1,
        source=FileSource.LAB,
        created_by=1,
    )
    assert a.id != b.id  # NOT unique — one row per occurrence


async def test_telegram_ids_by_hash_returns_all_newest_first(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # f8c row 26 (known-file reuse): every telegram id ever seen for a byte-hash,
    # newest first, so the intake can recognize a re-send of the same file.
    repo = FilesRepository(test_pool)
    for tg in ("A", "B"):
        await repo.insert(
            contact_id=None,
            category=FileCategory.UNCLASSIFIED,
            telegram_file_id=tg,
            content_hash="same",
            mime=None,
            size_bytes=1,
            source=FileSource.LAB,
            created_by=1,
        )
    # a NULL-telegram-id row of the same hash is ignored (nothing to re-send)
    await repo.insert(
        contact_id=None,
        category=FileCategory.UNCLASSIFIED,
        telegram_file_id=None,
        content_hash="same",
        mime=None,
        size_bytes=1,
        source=FileSource.LAB,
        created_by=1,
    )
    assert await repo.telegram_ids_by_hash("same") == ["B", "A"]
    assert await repo.telegram_ids_by_hash("absent") == []


async def test_by_telegram_file_id_returns_latest(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    repo = FilesRepository(test_pool)
    first = await repo.insert(
        contact_id=None,
        category=FileCategory.UNCLASSIFIED,
        telegram_file_id="SAME",
        content_hash="h1",
        mime=None,
        size_bytes=1,
        source=FileSource.LAB,
        created_by=1,
    )
    second = await repo.insert(
        contact_id=None,
        category=FileCategory.UNCLASSIFIED,
        telegram_file_id="SAME",
        content_hash="h2",
        mime=None,
        size_bytes=1,
        source=FileSource.LAB,
        created_by=1,
    )
    got = await repo.by_telegram_file_id("SAME")
    assert got is not None
    assert got.id == second.id > first.id


async def test_by_telegram_file_id_missing_returns_none(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    repo = FilesRepository(test_pool)
    assert await repo.by_telegram_file_id("nope") is None


async def test_insert_and_read_coerce_enum_fields(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # file_record_from_row must COERCE the raw text columns back to enum members
    # (the read-side validation gate) — not leave them as plain strings.
    repo = FilesRepository(test_pool)
    rec = await repo.insert(
        contact_id=None,
        category=FileCategory.UNCLASSIFIED,
        telegram_file_id="C",
        content_hash="h",
        mime=None,
        size_bytes=1,
        source=FileSource.LAB,
        created_by=1,
    )
    assert rec.category is FileCategory.UNCLASSIFIED
    assert rec.source is FileSource.LAB
    got = await repo.by_telegram_file_id("C")
    assert got is not None
    assert got.category is FileCategory.UNCLASSIFIED
    assert got.source is FileSource.LAB


@pytest.mark.parametrize("column", ["category", "source"])
async def test_read_raises_on_out_of_enum_value(
    test_pool: asyncpg.Pool, cleanup_pg: None, column: str
) -> None:
    # C4 fail-loud gate: an out-of-enum category/source persisted in the DB must
    # RAISE on read, never be silently coerced to a default — a silent fallback
    # would mask corruption (code-review finding [1], owner-decided). Guards
    # against a future try/except swallow around file_record_from_row, for BOTH
    # coerced columns.
    repo = FilesRepository(test_pool)
    rec = await repo.insert(
        contact_id=None,
        category=FileCategory.UNCLASSIFIED,
        telegram_file_id="BAD",
        content_hash="h",
        mime=None,
        size_bytes=1,
        source=FileSource.LAB,
        created_by=1,
    )
    # Corrupt the coerced column past every enum member (bypasses the typed insert).
    # `column` is a test-controlled parametrize literal, never user input.
    await test_pool.execute(
        f"UPDATE call_bot.files SET {column} = 'not_a_value' WHERE id = $1",
        rec.id,
    )
    with pytest.raises(ValueError):
        await repo.by_telegram_file_id("BAD")
