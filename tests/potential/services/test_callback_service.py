"""ReturnToQueueService unit tests -- callback-flow finalization (S6.9).

Mocks: asyncpg.Pool (full async-context manager chain), `EventReader`,
`ContactReturnToQueueWriter`. Verifies status resolution from LAST
`added_to_pipeline`, `available_from = today + 30d`, transactional rollback
translation, payload shape (NO `available_from`), and assigned_at reset.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest

from call_bot.repositories.protocols import ContactReturnToQueueWriter
from potential.errors import CallbackQueueWriteError
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.repositories.protocols import EventReader
from potential.services import callback_service as svc_mod
from potential.services.callback_service import ReturnToQueueService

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


class _ConnStub:
    """Minimal asyncpg-Connection-like stub: tracks fetchrow calls + transaction()."""

    def __init__(
        self,
        *,
        return_id: int = 100,
        raise_on_fetchrow: BaseException | None = None,
    ) -> None:
        self.fetchrow = AsyncMock()
        self.return_id = return_id
        self.raise_on_fetchrow = raise_on_fetchrow

        async def _fetchrow_impl(
            *_args: Any,
            **_kwargs: Any,
        ) -> dict[str, int] | None:
            if self.raise_on_fetchrow is not None:
                raise self.raise_on_fetchrow
            return {"id": self.return_id}

        self.fetchrow.side_effect = _fetchrow_impl
        # transaction() returns an async context manager.
        self.transaction = MagicMock(return_value=_AsyncCtx())


class _AsyncCtx:
    """Generic async context manager that yields nothing meaningful."""

    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, *exc_info: object) -> bool:
        return False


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
def events() -> AsyncMock:
    m = AsyncMock(spec=EventReader)
    m.get_for_contact = AsyncMock(return_value=[])
    return m


@pytest.fixture
def contacts() -> AsyncMock:
    m = AsyncMock(spec=ContactReturnToQueueWriter)
    m.return_to_queue_fields_on_conn = AsyncMock(return_value=None)
    return m


@pytest.fixture
def conn() -> _ConnStub:
    return _ConnStub(return_id=999)


@pytest.fixture
def pool(conn: _ConnStub) -> AsyncMock:
    return _make_pool(conn)


@pytest.fixture
def service(
    pool: AsyncMock,
    events: AsyncMock,
    contacts: AsyncMock,
) -> ReturnToQueueService:
    return ReturnToQueueService(pool=pool, events=events, contacts=contacts)


@pytest.fixture
def frozen_today(monkeypatch: pytest.MonkeyPatch) -> Iterator[date]:
    """Pin `business_today()` to 2026-04-25; service computes +30d → 2026-05-25."""
    fixed = date(2026, 4, 25)
    monkeypatch.setattr(svc_mod, "business_today", lambda: fixed)
    yield fixed


# ---- core path ----------------------------------------------------------


async def test_status_resolution_from_last_added_to_pipeline(
    service: ReturnToQueueService,
    events: AsyncMock,
    contacts: AsyncMock,
    frozen_today: date,
) -> None:
    """Multi-cycle history: status resolves from the LAST added_to_pipeline."""
    events.get_for_contact.return_value = [
        _ev(
            EventType.ADDED_TO_PIPELINE,
            eid=1,
            payload={"disposition": "thinking"},  # would yield "warm"
            ts=datetime(2026, 1, 1),
        ),
        _ev(
            EventType.CONTACT_RETURNED_TO_QUEUE,
            eid=2,
            payload={"reason_code": "no_show"},
            ts=datetime(2026, 2, 1),
        ),
        _ev(
            EventType.ADDED_TO_PIPELINE,
            eid=3,
            payload={"disposition": "wants_program"},  # latest -> "hot"
            ts=datetime(2026, 3, 1),
        ),
    ]
    eid = await service.return_to_queue(
        contact_id=42,
        telegram_id=7,
        reason_code="manager_custom",
        reason_ru="x",
        reason_uz="y",
        original_lang="ru",
        normalized_by_llm=True,
        previous_event_id=None,
    )
    assert eid == 999
    contacts.return_to_queue_fields_on_conn.assert_awaited_once()
    kw = contacts.return_to_queue_fields_on_conn.await_args.kwargs
    assert kw["status"] == "hot"


@pytest.mark.parametrize(
    ("disposition", "expected_status"),
    [
        ("wants_program", "hot"),
        ("manually_added", "hot"),
        ("thinking", "warm"),
    ],
)
async def test_disposition_to_status_mapping(
    service: ReturnToQueueService,
    events: AsyncMock,
    contacts: AsyncMock,
    frozen_today: date,
    disposition: str,
    expected_status: str,
) -> None:
    events.get_for_contact.return_value = [
        _ev(
            EventType.ADDED_TO_PIPELINE,
            payload={"disposition": disposition},
        ),
    ]
    await service.return_to_queue(
        contact_id=42,
        telegram_id=7,
        reason_code="manager_custom",
        reason_ru="x",
        reason_uz="y",
        original_lang="ru",
        normalized_by_llm=False,
        previous_event_id=None,
    )
    kw = contacts.return_to_queue_fields_on_conn.await_args.kwargs
    assert kw["status"] == expected_status


async def test_no_added_to_pipeline_falls_back_to_hot(
    service: ReturnToQueueService,
    events: AsyncMock,
    contacts: AsyncMock,
    frozen_today: date,
) -> None:
    events.get_for_contact.return_value = []
    await service.return_to_queue(
        contact_id=42,
        telegram_id=7,
        reason_code="manager_custom",
        reason_ru="x",
        reason_uz="y",
        original_lang="ru",
        normalized_by_llm=False,
        previous_event_id=None,
    )
    kw = contacts.return_to_queue_fields_on_conn.await_args.kwargs
    assert kw["status"] == "hot"


async def test_unknown_disposition_falls_back_to_hot(
    service: ReturnToQueueService,
    events: AsyncMock,
    contacts: AsyncMock,
    frozen_today: date,
) -> None:
    events.get_for_contact.return_value = [
        _ev(
            EventType.ADDED_TO_PIPELINE,
            payload={"disposition": "weird_value"},
        ),
    ]
    await service.return_to_queue(
        contact_id=42,
        telegram_id=7,
        reason_code="manager_custom",
        reason_ru="x",
        reason_uz="y",
        original_lang="ru",
        normalized_by_llm=False,
        previous_event_id=None,
    )
    kw = contacts.return_to_queue_fields_on_conn.await_args.kwargs
    assert kw["status"] == "hot"


# ---- available_from ----------------------------------------------------


async def test_available_from_is_business_today_plus_30d(
    service: ReturnToQueueService,
    events: AsyncMock,
    contacts: AsyncMock,
    frozen_today: date,
) -> None:
    events.get_for_contact.return_value = [
        _ev(EventType.ADDED_TO_PIPELINE, payload={"disposition": "wants_program"}),
    ]
    await service.return_to_queue(
        contact_id=42,
        telegram_id=7,
        reason_code="manager_custom",
        reason_ru="x",
        reason_uz="y",
        original_lang="ru",
        normalized_by_llm=False,
        previous_event_id=None,
    )
    kw = contacts.return_to_queue_fields_on_conn.await_args.kwargs
    assert kw["available_from"] == date(2026, 5, 25)


# ---- payload shape ----------------------------------------------------


async def test_no_available_from_in_event_payload(
    service: ReturnToQueueService,
    events: AsyncMock,
    contacts: AsyncMock,
    conn: _ConnStub,
    frozen_today: date,
) -> None:
    """Single source of truth: `contacts.available_from`. Event payload omits it."""
    events.get_for_contact.return_value = [
        _ev(EventType.ADDED_TO_PIPELINE, payload={"disposition": "wants_program"}),
    ]
    await service.return_to_queue(
        contact_id=42,
        telegram_id=7,
        reason_code="manager_custom",
        reason_ru="х",
        reason_uz="y",
        original_lang="ru",
        normalized_by_llm=True,
        previous_event_id=None,
    )
    # The 3rd positional arg of conn.fetchrow is the payload dict.
    call = conn.fetchrow.await_args
    assert call is not None
    payload = call.args[3]
    assert "available_from" not in payload
    assert payload["reason_code"] == "manager_custom"
    assert payload["reason_ru"] == "х"
    assert payload["reason_uz"] == "y"
    assert payload["original_lang"] == "ru"
    assert payload["normalized_by_llm"] is True


async def test_previous_event_id_included_when_provided(
    service: ReturnToQueueService,
    events: AsyncMock,
    conn: _ConnStub,
    frozen_today: date,
) -> None:
    events.get_for_contact.return_value = [
        _ev(EventType.ADDED_TO_PIPELINE, payload={"disposition": "wants_program"}),
    ]
    await service.return_to_queue(
        contact_id=42,
        telegram_id=7,
        reason_code="history_last",
        reason_ru="побочки",
        reason_uz="yon ta'sirlar",
        original_lang="ru",
        normalized_by_llm=False,
        previous_event_id=88,
    )
    call = conn.fetchrow.await_args
    assert call is not None
    payload = call.args[3]
    assert payload["previous_event_id"] == 88


async def test_previous_event_id_omitted_when_none(
    service: ReturnToQueueService,
    events: AsyncMock,
    conn: _ConnStub,
    frozen_today: date,
) -> None:
    events.get_for_contact.return_value = [
        _ev(EventType.ADDED_TO_PIPELINE, payload={"disposition": "wants_program"}),
    ]
    await service.return_to_queue(
        contact_id=42,
        telegram_id=7,
        reason_code="manager_custom",
        reason_ru="x",
        reason_uz="y",
        original_lang="ru",
        normalized_by_llm=False,
        previous_event_id=None,
    )
    call = conn.fetchrow.await_args
    assert call is not None
    payload = call.args[3]
    assert "previous_event_id" not in payload


# ---- error translation ----


async def test_postgres_error_wrapped_in_callback_queue_write_error(
    events: AsyncMock,
    contacts: AsyncMock,
    frozen_today: date,
) -> None:
    """asyncpg.PostgresError from the txn must become CallbackQueueWriteError."""
    events.get_for_contact.return_value = [
        _ev(EventType.ADDED_TO_PIPELINE, payload={"disposition": "wants_program"}),
    ]
    failing_conn = _ConnStub(
        raise_on_fetchrow=asyncpg.PostgresError("simulated db error"),
    )
    pool = _make_pool(failing_conn)
    service = ReturnToQueueService(pool=pool, events=events, contacts=contacts)

    with pytest.raises(CallbackQueueWriteError):
        await service.return_to_queue(
            contact_id=42,
            telegram_id=7,
            reason_code="manager_custom",
            reason_ru="x",
            reason_uz="y",
            original_lang="ru",
            normalized_by_llm=False,
            previous_event_id=None,
        )


async def test_interface_error_wrapped_in_callback_queue_write_error(
    events: AsyncMock,
    contacts: AsyncMock,
    frozen_today: date,
) -> None:
    """asyncpg.InterfaceError (connection-level) is also translated."""
    events.get_for_contact.return_value = [
        _ev(EventType.ADDED_TO_PIPELINE, payload={"disposition": "wants_program"}),
    ]
    failing_conn = _ConnStub(
        raise_on_fetchrow=asyncpg.InterfaceError("conn lost"),
    )
    pool = _make_pool(failing_conn)
    service = ReturnToQueueService(pool=pool, events=events, contacts=contacts)

    with pytest.raises(CallbackQueueWriteError):
        await service.return_to_queue(
            contact_id=42,
            telegram_id=7,
            reason_code="manager_custom",
            reason_ru="x",
            reason_uz="y",
            original_lang="ru",
            normalized_by_llm=False,
            previous_event_id=None,
        )


async def test_unique_violation_translated_with_dedup_message(
    events: AsyncMock,
    contacts: AsyncMock,
    frozen_today: date,
) -> None:
    """Partial UNIQUE index from migration 003 trips on duplicate write.

    The dedicated `except UniqueViolationError` branch (Phase S7 Task 0)
    translates to `CallbackQueueWriteError` with a discriminating message
    so the F-Silent retry handler can tell duplicates apart from real infra.
    """
    events.get_for_contact.return_value = [
        _ev(EventType.ADDED_TO_PIPELINE, payload={"disposition": "wants_program"}),
    ]
    failing_conn = _ConnStub(
        raise_on_fetchrow=asyncpg.UniqueViolationError("dup"),
    )
    pool = _make_pool(failing_conn)
    service = ReturnToQueueService(pool=pool, events=events, contacts=contacts)

    with pytest.raises(CallbackQueueWriteError, match="already returned_to_queue") as exc_info:
        await service.return_to_queue(
            contact_id=42,
            telegram_id=7,
            reason_code="manager_custom",
            reason_ru="x",
            reason_uz="y",
            original_lang="ru",
            normalized_by_llm=False,
            previous_event_id=None,
        )
    assert isinstance(exc_info.value.__cause__, asyncpg.UniqueViolationError)


# ---- assigned_at reset (via repository contract) ----


async def test_repository_called_with_correct_kwargs(
    service: ReturnToQueueService,
    events: AsyncMock,
    contacts: AsyncMock,
    frozen_today: date,
) -> None:
    """Service passes status + available_from; SQL UPDATE handles assigned_at NULL.

    This pins the service-side contract: the repo is called with the expected
    kwargs (and only those). The actual UPDATE clearing assigned_at is
    verified by `tests/call_bot/repositories/test_contact_repo*` integration
    tests against a real DB; this is the unit boundary.
    """
    events.get_for_contact.return_value = [
        _ev(EventType.ADDED_TO_PIPELINE, payload={"disposition": "thinking"}),
    ]
    await service.return_to_queue(
        contact_id=42,
        telegram_id=7,
        reason_code="manager_custom",
        reason_ru="x",
        reason_uz="y",
        original_lang="ru",
        normalized_by_llm=False,
        previous_event_id=None,
    )
    contacts.return_to_queue_fields_on_conn.assert_awaited_once()
    kw = contacts.return_to_queue_fields_on_conn.await_args.kwargs
    assert kw == {"status": "warm", "available_from": date(2026, 5, 25)}
    # First positional arg is the open conn, second is contact_id.
    assert contacts.return_to_queue_fields_on_conn.await_args.args[1] == 42
