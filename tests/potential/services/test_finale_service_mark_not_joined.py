"""FinaleService.mark_not_joined_program unit tests (Phase S6 Phase 7).

Mocks: `CandidateEventsRepository` (only `append` is exercised — single-event
write per `final-flow.md` Ветка B), `ContactInProgramWriter` (NEVER called
on this branch — `contacts.status` stays HOT/WARM), `asyncpg.Pool` (NEVER
acquired — no transaction needed).

Asserts:
- Successful append returns the new event id; payload contains
  `reason_code="not_joined"` + `reason_ru` + `reason_uz` + `original_lang`
  + `normalized_by_llm`.
- `event_type == CONTACT_NOT_JOINED_PROGRAM`.
- `contacts` repo is NEVER called (no status mutation).
- `pool.acquire` is NEVER called (no transaction).
- asyncpg PostgresError is translated at the outer boundary as `FinaleWriteError`.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest

from call_bot.repositories.protocols import ContactInProgramWriter
from potential.errors import FinaleWriteError
from potential.models.enums import EventType
from potential.repositories.candidate_events_repo import CandidateEventsRepository
from potential.services.finale_service import FinaleService


@pytest.fixture
def events() -> AsyncMock:
    m = AsyncMock(spec=CandidateEventsRepository)
    m.append = AsyncMock(return_value=777)
    return m


@pytest.fixture
def contacts() -> AsyncMock:
    return AsyncMock(spec=ContactInProgramWriter)


@pytest.fixture
def pool() -> AsyncMock:
    """asyncpg.Pool mock that records ALL attribute access so we can assert
    `pool.acquire` is never called by mark_not_joined_program."""
    return AsyncMock(spec=asyncpg.Pool)


@pytest.fixture
def service(
    pool: AsyncMock,
    events: AsyncMock,
    contacts: AsyncMock,
) -> FinaleService:
    return FinaleService(pool=pool, events=events, contacts=contacts)


async def test_successful_append_returns_event_id(
    service: FinaleService,
    events: AsyncMock,
    contacts: AsyncMock,
    pool: AsyncMock,
) -> None:
    eid = await service.mark_not_joined_program(
        contact_id=42,
        telegram_id=99,
        reason_ru="муж запретил",
        reason_uz="eri ruxsat bermadi",
        original_lang="uz",
        normalized_by_llm=True,
    )
    assert eid == 777
    events.append.assert_awaited_once()
    kwargs = events.append.await_args.kwargs
    assert kwargs["contact_id"] == 42
    assert kwargs["event_type"] == EventType.CONTACT_NOT_JOINED_PROGRAM
    assert kwargs["created_by"] == 99
    payload: dict[str, Any] = kwargs["payload"]
    assert payload == {
        "reason_code": "not_joined",
        "reason_ru": "муж запретил",
        "reason_uz": "eri ruxsat bermadi",
        "short_ru": "муж запретил",
        "short_uz": "eri ruxsat bermadi",
        "full_ru": "муж запретил",
        "full_uz": "eri ruxsat bermadi",
        "original_lang": "uz",
        "normalized_by_llm": True,
    }
    # Critical: contacts repo is NEVER called -- contacts.status must stay unchanged.
    assert contacts.method_calls == []
    # No transaction -- pool.acquire is NEVER called.
    assert not pool.acquire.called


async def test_contacts_status_not_modified(
    service: FinaleService,
    contacts: AsyncMock,
) -> None:
    """Ветка B contract: contacts.status stays HOT/WARM, only the event is written."""
    await service.mark_not_joined_program(
        contact_id=1,
        telegram_id=2,
        reason_ru="r",
        reason_uz="u",
        original_lang="ru",
        normalized_by_llm=False,
    )
    # No method call at all on the contacts writer mock.
    assert contacts.mock_calls == []


async def test_payload_with_normalized_by_llm_false(
    service: FinaleService,
    events: AsyncMock,
) -> None:
    """Manual-edit path: trainee bypassed LLM → normalized_by_llm=False is preserved."""
    await service.mark_not_joined_program(
        contact_id=10,
        telegram_id=20,
        reason_ru="custom",
        reason_uz="custom-uz",
        original_lang="ru",
        normalized_by_llm=False,
    )
    payload = events.append.await_args.kwargs["payload"]
    assert payload["normalized_by_llm"] is False
    assert payload["original_lang"] == "ru"


async def test_postgres_error_translated_to_finale_write_error(
    service: FinaleService,
    events: AsyncMock,
) -> None:
    events.append.side_effect = asyncpg.PostgresError("connection lost")
    with pytest.raises(FinaleWriteError) as exc_info:
        await service.mark_not_joined_program(
            contact_id=1,
            telegram_id=2,
            reason_ru="r",
            reason_uz="u",
            original_lang="ru",
            normalized_by_llm=True,
        )
    # `raise X from e` chain is preserved.
    assert isinstance(exc_info.value.__cause__, asyncpg.PostgresError)


async def test_unique_violation_translated_to_preconditions_not_met(
    service: FinaleService,
    events: AsyncMock,
) -> None:
    """Partial UNIQUE index from migration 003 trips on duplicate write.

    Translates to `FinalePreconditionsNotMet` (UserError) — handler treats as
    "already done", falls through to re-render the main card. Mirrors
    `mark_joined_program`'s UniqueViolation handling.
    """
    from potential.errors import FinalePreconditionsNotMet

    events.append.side_effect = asyncpg.UniqueViolationError("dup")
    with pytest.raises(
        FinalePreconditionsNotMet,
        match="already not_joined_program",
    ) as exc_info:
        await service.mark_not_joined_program(
            contact_id=42,
            telegram_id=99,
            reason_ru="r",
            reason_uz="u",
            original_lang="ru",
            normalized_by_llm=True,
        )
    assert isinstance(exc_info.value.__cause__, asyncpg.UniqueViolationError)


async def test_interface_error_translated_to_finale_write_error(
    service: FinaleService,
    events: AsyncMock,
) -> None:
    events.append.side_effect = asyncpg.InterfaceError("pool closed")
    with pytest.raises(FinaleWriteError):
        await service.mark_not_joined_program(
            contact_id=1,
            telegram_id=2,
            reason_ru="r",
            reason_uz="u",
            original_lang="ru",
            normalized_by_llm=True,
        )


async def test_unrelated_error_is_not_caught(
    service: FinaleService,
    events: AsyncMock,
) -> None:
    """Non-asyncpg errors (e.g. programming bugs) propagate untranslated."""
    events.append.side_effect = ValueError("bug")
    with pytest.raises(ValueError, match="bug"):
        await service.mark_not_joined_program(
            contact_id=1,
            telegram_id=2,
            reason_ru="r",
            reason_uz="u",
            original_lang="ru",
            normalized_by_llm=True,
        )


def test_method_signature_matches_protocol() -> None:
    """Structural check: NotJoinedMarker isinstance via @runtime_checkable.

    Validates the Protocol contract is honoured -- a refactor that drops or
    renames the method silently breaks the DI binding, this catches it early.
    """
    from potential.services.protocols import NotJoinedMarker

    instance = FinaleService(
        pool=MagicMock(),
        events=MagicMock(),
        contacts=MagicMock(),
    )
    assert isinstance(instance, NotJoinedMarker)
