"""ArchiveService unit tests -- archive finalization (S6 Phase 8).

Mocks: asyncpg.Pool (full async-context manager chain),
`CandidateEventsRepository.append_on_conn`, `ContactArchiveWriter`. Verifies
the three reason_code paths (auto_criteria / doctor_reject_reused /
manager_custom), payload shape, transactional rollback translation
(asyncpg.PostgresError + InterfaceError), and the UniqueViolationError →
ArchiveWriteError translation.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest

from call_bot.repositories.protocols import ContactArchiveWriter
from potential.errors import ArchiveWriteError
from potential.models.enums import EventType
from potential.repositories.candidate_events_repo import CandidateEventsRepository
from potential.services.archive_service import ArchiveService


class _AsyncCtx:
    """Generic async context manager that yields nothing meaningful."""

    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, *exc_info: object) -> bool:
        return False


class _ConnStub:
    """Minimal asyncpg-Connection-like stub: tracks transaction() invocation."""

    def __init__(self) -> None:
        # transaction() returns an async context manager.
        self.transaction = MagicMock(return_value=_AsyncCtx())


def _make_pool(conn: _ConnStub) -> AsyncMock:
    """Build an asyncpg.Pool mock whose `acquire()` yields `conn`."""
    pool = AsyncMock(spec=asyncpg.Pool)

    class _Acquire:
        async def __aenter__(self_inner) -> _ConnStub:
            return conn

        async def __aexit__(self_inner, *exc_info: object) -> bool:
            return False

    pool.acquire = MagicMock(return_value=_Acquire())
    return pool


@pytest.fixture
def conn() -> _ConnStub:
    return _ConnStub()


@pytest.fixture
def pool(conn: _ConnStub) -> AsyncMock:
    return _make_pool(conn)


@pytest.fixture
def events() -> AsyncMock:
    m = AsyncMock(spec=CandidateEventsRepository)
    m.append_on_conn = AsyncMock(return_value=777)
    return m


@pytest.fixture
def contacts() -> AsyncMock:
    m = AsyncMock(spec=ContactArchiveWriter)
    m.mark_archived_on_conn = AsyncMock(return_value=None)
    m.move_to_trash_on_conn = AsyncMock(return_value=None)
    return m


@pytest.fixture
def service(
    pool: AsyncMock,
    events: AsyncMock,
    contacts: AsyncMock,
) -> ArchiveService:
    return ArchiveService(pool=pool, events=events, contacts=contacts)


# ---- core paths --------------------------------------------------------


@pytest.mark.parametrize(
    ("reason_code", "criteria_matched"),
    [
        ("auto_criteria", ["age_out_of_range"]),
        ("auto_criteria", ["age_out_of_range", "no_children"]),
        ("doctor_reject_reused", []),
        ("manager_custom", []),
    ],
)
async def test_archive_writes_event_and_flips_status(
    service: ArchiveService,
    events: AsyncMock,
    contacts: AsyncMock,
    reason_code: str,
    criteria_matched: list[str],
) -> None:
    eid = await service.archive_contact(
        contact_id=42,
        telegram_id=7,
        reason_code=reason_code,
        reason_ru="ru reason",
        reason_uz="uz reason",
        criteria_matched=criteria_matched,
        original_lang="ru",
        normalized_by_llm=True,
    )
    assert eid == 777
    events.append_on_conn.assert_awaited_once()
    contacts.mark_archived_on_conn.assert_awaited_once()
    contacts.move_to_trash_on_conn.assert_awaited_once()
    # Verify event payload shape.
    kw = events.append_on_conn.await_args.kwargs
    assert kw["event_type"] is EventType.CONTACT_ARCHIVED
    assert kw["contact_id"] == 42
    assert kw["created_by"] == 7
    payload: dict[str, Any] = kw["payload"]
    assert payload["reason_code"] == reason_code
    assert payload["reason_ru"] == "ru reason"
    assert payload["reason_uz"] == "uz reason"
    assert payload["criteria_matched"] == criteria_matched
    assert payload["original_lang"] == "ru"
    assert payload["normalized_by_llm"] is True
    # Trash RPC kwargs.
    trash_kw = contacts.move_to_trash_on_conn.await_args.kwargs
    assert trash_kw == {"reason": "archived_by_manager", "by": 7}
    # contact_id is positional (after the conn arg).
    assert contacts.move_to_trash_on_conn.await_args.args[1] == 42


# ---- payload materialization (Sequence -> list) ------------------------


async def test_criteria_matched_is_materialized_to_list(
    service: ArchiveService,
    events: AsyncMock,
) -> None:
    """`criteria_matched` is typed Sequence[str] but persisted as list[str]."""
    crits: tuple[str, ...] = ("age_out_of_range", "cesarean_too_many")
    await service.archive_contact(
        contact_id=42,
        telegram_id=7,
        reason_code="auto_criteria",
        reason_ru="x",
        reason_uz="y",
        criteria_matched=crits,
        original_lang="ru",
        normalized_by_llm=False,
    )
    payload = events.append_on_conn.await_args.kwargs["payload"]
    assert isinstance(payload["criteria_matched"], list)
    assert payload["criteria_matched"] == ["age_out_of_range", "cesarean_too_many"]


# ---- error translation -------------------------------------------------


async def test_unique_violation_wrapped_in_archive_write_error(
    pool: AsyncMock,
    events: AsyncMock,
    contacts: AsyncMock,
) -> None:
    """Partial unique index trip -> ArchiveWriteError("contact already archived")."""
    events.append_on_conn.side_effect = asyncpg.UniqueViolationError("dup")
    service = ArchiveService(pool=pool, events=events, contacts=contacts)
    with pytest.raises(ArchiveWriteError, match="already archived"):
        await service.archive_contact(
            contact_id=42,
            telegram_id=7,
            reason_code="manager_custom",
            reason_ru="x",
            reason_uz="y",
            criteria_matched=[],
            original_lang="ru",
            normalized_by_llm=False,
        )
    # Status flip + trash move must NOT have happened (txn rolled back).
    contacts.mark_archived_on_conn.assert_not_awaited()
    contacts.move_to_trash_on_conn.assert_not_awaited()


async def test_postgres_error_wrapped_in_archive_write_error(
    pool: AsyncMock,
    events: AsyncMock,
    contacts: AsyncMock,
) -> None:
    events.append_on_conn.side_effect = asyncpg.PostgresError("simulated")
    service = ArchiveService(pool=pool, events=events, contacts=contacts)
    with pytest.raises(ArchiveWriteError, match="archive txn failed"):
        await service.archive_contact(
            contact_id=42,
            telegram_id=7,
            reason_code="manager_custom",
            reason_ru="x",
            reason_uz="y",
            criteria_matched=[],
            original_lang="ru",
            normalized_by_llm=False,
        )


async def test_interface_error_wrapped_in_archive_write_error(
    pool: AsyncMock,
    events: AsyncMock,
    contacts: AsyncMock,
) -> None:
    events.append_on_conn.side_effect = asyncpg.InterfaceError("conn lost")
    service = ArchiveService(pool=pool, events=events, contacts=contacts)
    with pytest.raises(ArchiveWriteError, match="archive txn failed"):
        await service.archive_contact(
            contact_id=42,
            telegram_id=7,
            reason_code="manager_custom",
            reason_ru="x",
            reason_uz="y",
            criteria_matched=[],
            original_lang="ru",
            normalized_by_llm=False,
        )


async def test_rollback_when_move_to_trash_fails(
    pool: AsyncMock,
    events: AsyncMock,
    contacts: AsyncMock,
) -> None:
    """Mid-transaction failure (move_to_trash) translates to ArchiveWriteError.

    The event INSERT and status flip already happened on `conn` but the
    enclosing `conn.transaction()` rolls them back when the exception bubbles.
    The unit test focuses on the error translation; integration tests verify
    the actual rollback against a real DB.
    """
    contacts.move_to_trash_on_conn.side_effect = asyncpg.PostgresError("trash failed")
    service = ArchiveService(pool=pool, events=events, contacts=contacts)
    with pytest.raises(ArchiveWriteError, match="archive txn failed"):
        await service.archive_contact(
            contact_id=42,
            telegram_id=7,
            reason_code="auto_criteria",
            reason_ru="x",
            reason_uz="y",
            criteria_matched=["age_out_of_range"],
            original_lang="ru",
            normalized_by_llm=False,
        )
    # Event INSERT + mark_archived were called before the failure.
    events.append_on_conn.assert_awaited_once()
    contacts.mark_archived_on_conn.assert_awaited_once()
