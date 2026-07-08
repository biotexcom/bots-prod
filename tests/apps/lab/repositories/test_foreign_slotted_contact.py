"""fix-2b §4.3 — the anti-fraud lookup against real PG: slotted-only authority."""

from collections.abc import AsyncIterator
from pathlib import Path

import asyncpg
import pytest
import pytest_asyncio

from apps.lab.models.enums import LabEventType, LabProgram
from apps.lab.repositories.lab_repo import LabRepository
from libs.files.repo import FilesRepository
from libs.models.enums import FileCategory, FileSource
from tests.conftest import create_test_contact_pg

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


async def test_guard_sql_literals_match_the_enum_and_payload_key_that_write_them() -> (
    None
):
    # DRIFT-LOCK. The guard's authority is three hardcoded SQL literals:
    # `event_type = 'analysis_slotted'` + `payload->>'file_id'` in the repo query,
    # and the SAME pair in the lab/007 partial expression index. Production WRITES
    # them from `LabEventType.ANALYSIS_SLOTTED` and the `"file_id"` payload key.
    # Rename either and the guard silently stops protecting: prod writes the new
    # value, the query still probes the old one, the index predicate goes stale —
    # and NO other test goes red, because every test in this file inserts the
    # literal itself. This test is the only thing standing between a routine
    # enum rename and a dead anti-fraud gate.
    assert LabEventType.ANALYSIS_SLOTTED.value == "analysis_slotted"

    repo_src = Path("apps/lab/repositories/lab_repo.py").read_text()
    assert "le.event_type = 'analysis_slotted'" in repo_src
    assert "le.payload->>'file_id'" in repo_src

    migration = Path(
        "db/migrations/lab/007_events_slotted_file_id_index.sql"
    ).read_text()
    assert "WHERE event_type = 'analysis_slotted'" in migration
    assert "(payload->>'file_id')" in migration

    # ...and the WRITER whose key the query joins on.
    service_src = Path("apps/lab/services/lab_intake_service.py").read_text()
    assert '"file_id": inp.file_id' in service_src


@pytest_asyncio.fixture(loop_scope="session")
async def cleanup_files(db_pool: asyncpg.Pool) -> AsyncIterator[None]:
    await db_pool.execute("DELETE FROM call_bot.files")
    yield
    await db_pool.execute("DELETE FROM call_bot.files")


async def _file_row(pool: asyncpg.Pool, *, tg_id: str, content_hash: str) -> None:
    await FilesRepository(pool).insert(
        contact_id=None,  # lab capture is contact-less historically — the
        # lookup must NOT depend on files.contact_id (fork 2)
        category=FileCategory.UNCLASSIFIED,
        telegram_file_id=tg_id,
        content_hash=content_hash,
        mime="image/jpeg",
        size_bytes=1,
        source=FileSource.LAB,
        created_by=1,
    )


async def _slotted_send(
    pool: asyncpg.Pool, repo: LabRepository, *, contact_id: int | None, tg_id: str
) -> int:
    send_id = await repo.create_send(
        lab_id=1,
        program=LabProgram.DONOR,
        passport_file_id="p",
        contact_id=contact_id,
    )
    await pool.execute(
        "INSERT INTO call_bot.lab_events (send_id, event_type, payload) "
        "VALUES ($1, 'analysis_slotted', $2)",
        send_id,
        {"file_id": tg_id, "panel_item": "oak", "verdict": "accepted"},
    )
    return send_id


async def test_hit_names_the_other_girl(
    db_pool: asyncpg.Pool, cleanup_pg: None, cleanup_lab: None, cleanup_files: None
) -> None:
    repo = LabRepository(db_pool)
    girl_a = await create_test_contact_pg(db_pool, name="Karimova Aziza")
    await _file_row(db_pool, tg_id="TG_A", content_hash="H1")
    await _slotted_send(db_pool, repo, contact_id=girl_a.id, tg_id="TG_A")

    hit = await repo.foreign_slotted_contact(
        content_hash="H1", exclude_contact_id=girl_a.id + 1000
    )
    assert hit is not None
    assert hit.contact_id == girl_a.id
    assert hit.display_name == "Karimova Aziza"


async def test_same_girl_is_not_foreign(
    db_pool: asyncpg.Pool, cleanup_pg: None, cleanup_lab: None, cleanup_files: None
) -> None:
    repo = LabRepository(db_pool)
    girl_a = await create_test_contact_pg(db_pool, name="Karimova Aziza")
    await _file_row(db_pool, tg_id="TG_A", content_hash="H1")
    await _slotted_send(db_pool, repo, contact_id=girl_a.id, tg_id="TG_A")

    assert (
        await repo.foreign_slotted_contact(
            content_hash="H1", exclude_contact_id=girl_a.id
        )
        is None
    )


async def test_captured_but_never_slotted_is_not_foreign(
    db_pool: asyncpg.Pool, cleanup_pg: None, cleanup_lab: None, cleanup_files: None
) -> None:
    # fork 2: a file merely CAPTURED (or slotted-then-rejected) for another
    # girl never poisons the hash — only analysis_slotted counts.
    repo = LabRepository(db_pool)
    girl_a = await create_test_contact_pg(db_pool, name="A")
    await _file_row(db_pool, tg_id="TG_A", content_hash="H1")
    send_id = await repo.create_send(
        lab_id=1,
        program=LabProgram.DONOR,
        passport_file_id="p",
        contact_id=girl_a.id,
    )
    await db_pool.execute(
        "INSERT INTO call_bot.lab_events (send_id, event_type, payload) "
        "VALUES ($1, 'analysis_rejected', $2)",
        send_id,
        {"file_id": "TG_A", "verdict": "rejected_foreign"},
    )
    assert (
        await repo.foreign_slotted_contact(
            content_hash="H1", exclude_contact_id=999_999
        )
        is None
    )


async def test_contactless_send_is_not_foreign(
    db_pool: asyncpg.Pool, cleanup_pg: None, cleanup_lab: None, cleanup_files: None
) -> None:
    # A pre-1c send (contact_id NULL) can never accuse anyone.
    repo = LabRepository(db_pool)
    await _file_row(db_pool, tg_id="TG_A", content_hash="H1")
    await _slotted_send(db_pool, repo, contact_id=None, tg_id="TG_A")
    assert (
        await repo.foreign_slotted_contact(
            content_hash="H1", exclude_contact_id=999_999
        )
        is None
    )


async def test_newest_slotted_hit_wins(
    db_pool: asyncpg.Pool, cleanup_pg: None, cleanup_lab: None, cleanup_files: None
) -> None:
    repo = LabRepository(db_pool)
    girl_a = await create_test_contact_pg(db_pool, name="A First")
    girl_c = await create_test_contact_pg(db_pool, name="C Latest")
    await _file_row(db_pool, tg_id="TG_1", content_hash="H1")
    await _file_row(db_pool, tg_id="TG_2", content_hash="H1")
    await _slotted_send(db_pool, repo, contact_id=girl_a.id, tg_id="TG_1")
    await _slotted_send(db_pool, repo, contact_id=girl_c.id, tg_id="TG_2")

    hit = await repo.foreign_slotted_contact(
        content_hash="H1", exclude_contact_id=999_999
    )
    assert hit is not None
    assert hit.contact_id == girl_c.id  # newest lab_events row wins


async def test_hit_with_null_name_falls_back_to_dash(
    db_pool: asyncpg.Pool, cleanup_pg: None, cleanup_lab: None, cleanup_files: None
) -> None:
    # call_bot.contacts.name is NULLABLE. `display_name` is typed `str` and the
    # board renders it verbatim, so the repo coerces NULL → "—". Dropping the
    # `or "—"` leaves every other repo test green while ForeignDuplicate holds
    # None against a `str` annotation.
    repo = LabRepository(db_pool)
    nameless = await create_test_contact_pg(db_pool, name="tmp")
    await db_pool.execute(
        "UPDATE call_bot.contacts SET name=NULL WHERE id=$1", nameless.id
    )
    await _file_row(db_pool, tg_id="TG_N", content_hash="H_NULL")
    await _slotted_send(db_pool, repo, contact_id=nameless.id, tg_id="TG_N")

    hit = await repo.foreign_slotted_contact(
        content_hash="H_NULL", exclude_contact_id=999_999
    )
    assert hit is not None
    assert hit.contact_id == nameless.id
    assert hit.display_name == "—"
