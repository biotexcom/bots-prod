"""FilesRepository — insert / set_gs_uri / latest-by-file_id (real PG)."""

import asyncpg
import pytest

from libs.files.repo import FilesRepository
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
        category="unclassified",
        telegram_file_id="F1",
        content_hash="h",
        mime="application/pdf",
        size_bytes=10,
        source="lab",
        created_by=42,
    )
    assert rec.id > 0
    assert rec.gs_uri is None
    await repo.set_gs_uri(rec.id, "gs://b/k")
    got = await repo.by_telegram_file_id("F1")
    assert got is not None
    assert got.gs_uri == "gs://b/k"
    assert got.contact_id == contact.id


async def test_duplicate_hash_is_a_second_row(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    repo = FilesRepository(test_pool)
    a = await repo.insert(
        contact_id=None,
        category="unclassified",
        telegram_file_id="A",
        content_hash="dup",
        mime=None,
        size_bytes=1,
        source="lab",
        created_by=1,
    )
    b = await repo.insert(
        contact_id=None,
        category="unclassified",
        telegram_file_id="B",
        content_hash="dup",
        mime=None,
        size_bytes=1,
        source="lab",
        created_by=1,
    )
    assert a.id != b.id  # NOT unique — one row per occurrence


async def test_by_telegram_file_id_returns_latest(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    repo = FilesRepository(test_pool)
    first = await repo.insert(
        contact_id=None,
        category="unclassified",
        telegram_file_id="SAME",
        content_hash="h1",
        mime=None,
        size_bytes=1,
        source="lab",
        created_by=1,
    )
    second = await repo.insert(
        contact_id=None,
        category="unclassified",
        telegram_file_id="SAME",
        content_hash="h2",
        mime=None,
        size_bytes=1,
        source="lab",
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
