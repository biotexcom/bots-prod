"""FinaleService.mark_joined_program unit tests (Phase S6 Phase 6).

Mocks:
  - asyncpg.Pool (full async-context manager chain via `_make_pool`).
  - `CandidateEventsRepository` (concrete dep, see provider docstring) —
    only `get_for_contact` + `append_on_conn` exercised.
  - `ContactInProgramWriter` — `mark_in_program_on_conn`.

Verifies:
  - Met preconditions → event written + `mark_in_program_on_conn` called +
    returns event_id; payload shape (`reason_code="joined"`, both ids).
  - Not-met preconditions (no analysis_result) → raises
    `FinalePreconditionsNotMet`, NO DB writes.
  - Already-joined contact (`asyncpg.UniqueViolationError` on insert) →
    raises `FinalePreconditionsNotMet`.
  - `asyncpg.PostgresError` (other) → raises `FinaleWriteError`.
  - `asyncpg.InterfaceError` → raises `FinaleWriteError`.
  - Stale-keyboard finalization-event prevents writes (any of the 5
    finalization events flips precondition to met=False).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest

from apps.call_bot.repositories.protocols import ContactInProgramWriter
from apps.potential.errors import FinalePreconditionsNotMet, FinaleWriteError
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, ReasonCode
from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from apps.potential.services.finale_service import FinaleService

# ---- helpers ------------------------------------------------------------


def _ev(
    et: EventType,
    *,
    eid: int = 1,
    payload: dict[str, Any] | None = None,
    ts: datetime | None = None,
) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=42,
        event_type=et,
        payload=payload or {},
        created_at=ts or datetime(2026, 4, 1),
        created_by=None,
    )


def _events_met() -> list[CandidateEvent]:
    """Build a canonical event chain that satisfies finale preconditions.

    Order matches CandidateEventsRepository.get_for_contact (asc by created_at
    then id). This is what `compute_finale_preconditions` will see.
    """
    return [
        _ev(
            EventType.ADDED_TO_PIPELINE,
            eid=1,
            payload={"disposition": "wants_program"},
            ts=datetime(2026, 1, 1),
        ),
        _ev(
            EventType.ACTION_COMPLETED,
            eid=10,
            payload={"reason_code": ReasonCode.COKE_COURSE_FINISHED.value},
            ts=datetime(2026, 2, 1),
        ),
        _ev(
            EventType.ANALYSIS_RESULT,
            eid=20,
            payload={"verdict": "ok"},
            ts=datetime(2026, 3, 1),
        ),
    ]


class _AsyncCtx:
    """Generic async context manager that yields nothing meaningful."""

    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, *exc_info: object) -> bool:
        return False


def _make_pool(conn: object) -> AsyncMock:
    pool = AsyncMock(spec=asyncpg.Pool)

    class _Acquire:
        async def __aenter__(self_inner) -> object:
            return conn

        async def __aexit__(self_inner, *exc_info: object) -> bool:
            return False

    pool.acquire = MagicMock(return_value=_Acquire())
    return pool


def _make_conn() -> MagicMock:
    """Stub conn: only `transaction()` returns an async ctx; no fetchrow on
    the conn itself — the repo mock owns `append_on_conn`."""
    conn = MagicMock(spec=asyncpg.Connection)
    conn.transaction = MagicMock(return_value=_AsyncCtx())
    return conn


@pytest.fixture
def events_repo() -> AsyncMock:
    m = AsyncMock(spec=CandidateEventsRepository)
    m.get_for_contact = AsyncMock(return_value=_events_met())
    # The in-transaction guard read sees the SAME events as the precondition
    # read — a divergent stub would test a world that cannot exist.
    m.get_for_contact_on_conn = AsyncMock(return_value=_events_met())
    m.append_on_conn = AsyncMock(return_value=999)
    return m


@pytest.fixture
def contacts() -> AsyncMock:
    m = AsyncMock(spec=ContactInProgramWriter)
    m.mark_in_program_on_conn = AsyncMock(return_value=None)
    return m


@pytest.fixture
def conn() -> MagicMock:
    return _make_conn()


@pytest.fixture
def pool(conn: MagicMock) -> AsyncMock:
    return _make_pool(conn)


@pytest.fixture
def service(
    pool: AsyncMock,
    events_repo: AsyncMock,
    contacts: AsyncMock,
) -> FinaleService:
    return FinaleService(pool=pool, events=events_repo, contacts=contacts)


# ---- happy path ---------------------------------------------------------


async def test_met_preconditions_writes_event_and_updates_status(
    service: FinaleService,
    events_repo: AsyncMock,
    contacts: AsyncMock,
    conn: MagicMock,
) -> None:
    eid = await service.mark_joined_program(
        contact_id=42,
        telegram_id=7,
        previous_coke_event_id=10,
        previous_analysis_event_id=20,
    )
    assert eid == 999
    # Event written via append_on_conn:
    events_repo.append_on_conn.assert_awaited_once()
    call = events_repo.append_on_conn.await_args
    # First positional is the conn we vend to the service.
    assert call.args[0] is conn
    assert call.kwargs["contact_id"] == 42
    assert call.kwargs["event_type"] == EventType.CONTACT_JOINED_PROGRAM
    assert call.kwargs["created_by"] == 7
    payload = call.kwargs["payload"]
    assert payload == {
        "reason_code": "joined",
        "previous_coke_event_id": 10,
        "previous_analysis_event_id": 20,
    }
    # And the contacts UPDATE:
    contacts.mark_in_program_on_conn.assert_awaited_once_with(conn, 42)
    # The row lock BEFORE the guard read — mark_in_program_on_conn is a blind
    # UPDATE, so without this lock two concurrent joins would both pass the
    # guard and double-write the terminal event (design G4).
    contacts.lock_contact_on_conn.assert_awaited_once_with(conn, 42)


async def test_payload_uses_caller_supplied_event_ids(
    service: FinaleService,
    events_repo: AsyncMock,
) -> None:
    """Caller's ids are written verbatim — service does NOT re-derive them."""
    await service.mark_joined_program(
        contact_id=42,
        telegram_id=7,
        previous_coke_event_id=88,
        previous_analysis_event_id=77,
    )
    payload = events_repo.append_on_conn.await_args.kwargs["payload"]
    assert payload["previous_coke_event_id"] == 88
    assert payload["previous_analysis_event_id"] == 77


# ---- not-met preconditions ---------------------------------------------


async def test_no_analysis_event_blocks_with_user_error(
    service: FinaleService,
    events_repo: AsyncMock,
    contacts: AsyncMock,
) -> None:
    """No ANALYSIS_RESULT → met=False → FinalePreconditionsNotMet, no writes."""
    events_repo.get_for_contact.return_value = [
        _ev(EventType.ADDED_TO_PIPELINE, payload={"disposition": "wants_program"}),
        _ev(
            EventType.ACTION_COMPLETED,
            eid=10,
            payload={"reason_code": ReasonCode.COKE_COURSE_FINISHED.value},
        ),
        # No ANALYSIS_RESULT event present.
    ]
    with pytest.raises(FinalePreconditionsNotMet):
        await service.mark_joined_program(
            contact_id=42,
            telegram_id=7,
            previous_coke_event_id=10,
            previous_analysis_event_id=20,
        )
    events_repo.append_on_conn.assert_not_awaited()
    contacts.mark_in_program_on_conn.assert_not_awaited()


async def test_no_coke_event_blocks_with_user_error(
    service: FinaleService,
    events_repo: AsyncMock,
) -> None:
    events_repo.get_for_contact.return_value = [
        _ev(EventType.ADDED_TO_PIPELINE, payload={"disposition": "wants_program"}),
        _ev(EventType.ANALYSIS_RESULT, eid=20, payload={"verdict": "ok"}),
        # No coke ACTION_COMPLETED event present.
    ]
    with pytest.raises(FinalePreconditionsNotMet):
        await service.mark_joined_program(
            contact_id=42,
            telegram_id=7,
            previous_coke_event_id=10,
            previous_analysis_event_id=20,
        )


async def test_latest_analysis_result_treatment_supersedes_ok(
    service: FinaleService,
    events_repo: AsyncMock,
) -> None:
    """A treatment-needed verdict AFTER an ok verdict flips met=False."""
    events_repo.get_for_contact.return_value = [
        _ev(EventType.ADDED_TO_PIPELINE, payload={"disposition": "wants_program"}),
        _ev(
            EventType.ACTION_COMPLETED,
            eid=10,
            payload={"reason_code": ReasonCode.COKE_COURSE_FINISHED.value},
        ),
        _ev(EventType.ANALYSIS_RESULT, eid=20, payload={"verdict": "ok"}),
        _ev(
            EventType.ANALYSIS_RESULT,
            eid=21,
            payload={"verdict": "treatment_needed"},
            ts=datetime(2026, 4, 1),
        ),
    ]
    with pytest.raises(FinalePreconditionsNotMet):
        await service.mark_joined_program(
            contact_id=42,
            telegram_id=7,
            previous_coke_event_id=10,
            previous_analysis_event_id=20,
        )


@pytest.mark.parametrize(
    "finalization_event",
    [
        EventType.CONTACT_ARCHIVED,
        EventType.CONTACT_RETURNED_TO_QUEUE,
        EventType.CONTACT_JOINED_PROGRAM,
        EventType.CONTACT_NOT_JOINED_PROGRAM,
        EventType.CONTACT_REJECTED,
    ],
)
async def test_existing_finalization_event_blocks(
    service: FinaleService,
    events_repo: AsyncMock,
    finalization_event: EventType,
) -> None:
    """Any finalization-class event already present forces met=False."""
    events_repo.get_for_contact.return_value = [
        *_events_met(),
        _ev(finalization_event, eid=99, ts=datetime(2026, 4, 1)),
    ]
    with pytest.raises(FinalePreconditionsNotMet):
        await service.mark_joined_program(
            contact_id=42,
            telegram_id=7,
            previous_coke_event_id=10,
            previous_analysis_event_id=20,
        )


# ---- DB-level dedup ----------------------------------------------------


async def test_unique_violation_translated_to_user_error(
    events_repo: AsyncMock,
    contacts: AsyncMock,
) -> None:
    """`asyncpg.UniqueViolationError` -> FinalePreconditionsNotMet (already done)."""
    # Build a service whose append_on_conn raises the violation.
    events_repo.append_on_conn.side_effect = asyncpg.UniqueViolationError(
        "duplicate key value violates unique constraint",
    )
    pool = _make_pool(_make_conn())
    svc = FinaleService(pool=pool, events=events_repo, contacts=contacts)
    with pytest.raises(FinalePreconditionsNotMet):
        await svc.mark_joined_program(
            contact_id=42,
            telegram_id=7,
            previous_coke_event_id=10,
            previous_analysis_event_id=20,
        )


# ---- infra error wrapping ----------------------------------------------


async def test_postgres_error_wrapped_as_finale_write_error(
    events_repo: AsyncMock,
    contacts: AsyncMock,
) -> None:
    events_repo.append_on_conn.side_effect = asyncpg.PostgresError(
        "simulated db error",
    )
    pool = _make_pool(_make_conn())
    svc = FinaleService(pool=pool, events=events_repo, contacts=contacts)
    with pytest.raises(FinaleWriteError):
        await svc.mark_joined_program(
            contact_id=42,
            telegram_id=7,
            previous_coke_event_id=10,
            previous_analysis_event_id=20,
        )


async def test_interface_error_wrapped_as_finale_write_error(
    events_repo: AsyncMock,
    contacts: AsyncMock,
) -> None:
    events_repo.append_on_conn.side_effect = asyncpg.InterfaceError("conn lost")
    pool = _make_pool(_make_conn())
    svc = FinaleService(pool=pool, events=events_repo, contacts=contacts)
    with pytest.raises(FinaleWriteError):
        await svc.mark_joined_program(
            contact_id=42,
            telegram_id=7,
            previous_coke_event_id=10,
            previous_analysis_event_id=20,
        )


async def test_contact_writer_failure_wrapped_as_finale_write_error(
    events_repo: AsyncMock,
    contacts: AsyncMock,
) -> None:
    """Failure on the second statement (contacts UPDATE) also wraps + rolls back."""
    contacts.mark_in_program_on_conn.side_effect = asyncpg.PostgresError(
        "FK violation",
    )
    pool = _make_pool(_make_conn())
    svc = FinaleService(pool=pool, events=events_repo, contacts=contacts)
    with pytest.raises(FinaleWriteError):
        await svc.mark_joined_program(
            contact_id=42,
            telegram_id=7,
            previous_coke_event_id=10,
            previous_analysis_event_id=20,
        )
