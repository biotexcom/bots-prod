"""fix-2b §4.3 — the anti-fraud lookup against real PG: slotted-only authority."""

from collections.abc import AsyncIterator

import asyncpg
import pytest
import pytest_asyncio

from apps.lab.models.enums import LabProgram
from apps.lab.repositories.lab_repo import LabRepository
from libs.files.repo import FilesRepository
from libs.models.enums import FileCategory, FileSource
from tests.conftest import create_test_contact_pg

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


@pytest_asyncio.fixture(loop_scope="session")
async def cleanup_files(db_pool: asyncpg.Pool) -> AsyncIterator[None]:
    await db_pool.execute("DELETE FROM call_bot.files")
    yield
    await db_pool.execute("DELETE FROM call_bot.files")


async def _file_row(
    pool: asyncpg.Pool, *, tg_id: str, content_hash: str
) -> None:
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
