"""The phone-keyed history query — exactly what LOCKED §11 lets onto the screen."""

from __future__ import annotations

from typing import Any

import asyncpg
import pytest
import pytest_asyncio

from apps.call_bot.models.history_entry import HistoryEntryKind
from apps.call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from db.migrate import run_migrations
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


@pytest_asyncio.fixture
async def phone_repo(test_pool: asyncpg.Pool) -> ContactPhoneRepository:
    return ContactPhoneRepository(test_pool)


async def _trashed_with_phone(
    pool: asyncpg.Pool,
    phone: str,
    reason: str,
    *,
    event: dict[str, Any] | None = None,
) -> int:
    """A trashed contact owning `phone`, optionally with an archive event."""
    contact = await create_test_contact_pg(pool)
    await pool.execute(
        "INSERT INTO call_bot.contact_phones (contact_id, phone) VALUES ($1, $2)",
        contact.id,
        phone,
    )
    if event is not None:
        await pool.execute(
            """INSERT INTO call_bot.candidate_events
                   (contact_id, event_type, payload, created_by)
               VALUES ($1, 'contact_archived', $2::jsonb, NULL)""",
            contact.id,
            event,
        )
    await pool.execute(
        "SELECT call_bot.move_to_trash($1, $2, NULL)", contact.id, reason
    )
    return contact.id


def _archive_event(
    *, full_ru: str = "", full_uz: str = "", criteria: list[str] | None = None
) -> dict[str, Any]:
    return {
        "reason_code": "manager_custom",
        "full_ru": full_ru,
        "full_uz": full_uz,
        "criteria_matched": criteria or [],
        "original_lang": "ru",
        "normalized_by_llm": False,
    }


class TestGetPhoneHistory:
    async def test_a_rejected_row_is_a_disposition_entry(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        await _trashed_with_phone(test_pool, "998911000001", "rejected")

        entries = await phone_repo.get_phone_history(["998911000001"])

        assert len(entries) == 1
        assert entries[0].kind is HistoryEntryKind.DISPOSITION
        assert entries[0].disposition == "rejected"

    async def test_a_wrong_gender_row_is_a_disposition_entry(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        await _trashed_with_phone(test_pool, "998911000002", "wrong_gender")

        entries = await phone_repo.get_phone_history(["998911000002"])

        assert [e.kind for e in entries] == [HistoryEntryKind.DISPOSITION]
        assert entries[0].disposition == "wrong_gender"

    async def test_an_archive_with_criteria_is_a_criteria_entry(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        await _trashed_with_phone(
            test_pool,
            "998911000003",
            "archived_by_manager",
            event=_archive_event(criteria=["age_out_of_range"]),
        )

        entries = await phone_repo.get_phone_history(["998911000003"])

        assert entries[0].kind is HistoryEntryKind.ARCHIVE_CRITERIA
        assert entries[0].criteria == ("age_out_of_range",)

    async def test_an_archive_with_text_is_a_text_entry(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        await _trashed_with_phone(
            test_pool,
            "998911000004",
            "archived_by_manager",
            event=_archive_event(
                full_ru="Пока не хочет", full_uz="Hozircha xohlamaydi"
            ),
        )

        entries = await phone_repo.get_phone_history(["998911000004"])

        assert entries[0].kind is HistoryEntryKind.ARCHIVE_TEXT
        assert entries[0].full_ru == "Пока не хочет"
        assert entries[0].full_uz == "Hozircha xohlamaydi"

    async def test_an_archive_without_an_event_is_a_bare_entry(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        await _trashed_with_phone(test_pool, "998911000005", "archived_by_manager")

        entries = await phone_repo.get_phone_history(["998911000005"])

        assert entries[0].kind is HistoryEntryKind.ARCHIVE_BARE

    async def test_a_not_reached_disposition_never_reaches_the_screen(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        # «занято это не архив, только случаи когда дозвонилась» — owner.
        await _trashed_with_phone(test_pool, "998911000006", "not_exists")

        assert await phone_repo.get_phone_history(["998911000006"]) == []

    async def test_a_return_to_queue_event_never_reaches_the_screen(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        # 108 of them on production against 9 archives — they would bury it.
        contact = await create_test_contact_pg(test_pool)
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones (contact_id, phone) VALUES ($1, $2)",
            contact.id,
            "998911000007",
        )
        await test_pool.execute(
            """INSERT INTO call_bot.candidate_events
                   (contact_id, event_type, payload, created_by)
               VALUES ($1, 'contact_returned_to_queue', '{}'::jsonb, NULL)""",
            contact.id,
        )

        assert await phone_repo.get_phone_history(["998911000007"]) == []

    async def test_entries_come_back_oldest_first(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        for reason in ("rejected", "wrong_gender", "archived_by_manager"):
            await _trashed_with_phone(test_pool, "998911000008", reason)

        entries = await phone_repo.get_phone_history(["998911000008"])

        assert len(entries) == 3
        assert [e.happened_at for e in entries] == sorted(
            e.happened_at for e in entries
        )
        assert entries[0].disposition == "rejected"

    async def test_a_plus_prefixed_trash_phone_matches_its_digit_key(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        await _trashed_with_phone(test_pool, "+998911000009", "rejected")

        entries = await phone_repo.get_phone_history(["998911000009"])

        assert len(entries) == 1

    async def test_empty_input_returns_nothing(
        self, phone_repo: ContactPhoneRepository
    ) -> None:
        assert await phone_repo.get_phone_history([]) == []
