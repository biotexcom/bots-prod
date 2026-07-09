"""ProducerOutcomeService — the C7 DB-outcome seatbelt, every arm (Post-work
review: the passport/link arms were previously untested — a `>` → `>=`
regression would false-negative a successfully linked passport)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.producer_outcome import ProducerOutcomeService


def _event(
    event_id: int,
    event_type: EventType,
    payload: dict[str, object] | None = None,
) -> CandidateEvent:
    return CandidateEvent(
        id=event_id,
        contact_id=101,
        event_type=event_type,
        payload=payload or {},
        created_at=datetime(2026, 7, 4, tzinfo=UTC),
        created_by=77,
    )


def _service(
    *,
    events_after: list[CandidateEvent],
    program_after: str | None = None,
    passports_after: int = 0,
) -> ProducerOutcomeService:
    events = AsyncMock()
    events.get_for_contact.side_effect = [[], events_after]
    program = AsyncMock()
    program.get_program_type.side_effect = [None, program_after]
    passports = AsyncMock()
    passports.max_id_for_contact.side_effect = [0, passports_after]
    return ProducerOutcomeService(events=events, program=program, passports=passports)


async def _outcome(svc: ProducerOutcomeService) -> tuple[bool, bool]:
    snap = await svc.take_snapshot(101)
    result = await svc.outcome(101, snap)
    return result.ok, result.sent


async def test_sent_event_arm() -> None:
    svc = _service(events_after=[_event(1, EventType.SENT_TO_LAB)])
    assert await _outcome(svc) == (True, True)


async def test_link_event_arm_is_ok_but_not_sent() -> None:
    svc = _service(events_after=[_event(1, EventType.CONTACT_LINK_SUSPECTED)])
    assert await _outcome(svc) == (True, False)


async def test_program_change_arm() -> None:
    svc = _service(events_after=[], program_after="surrogate")
    assert await _outcome(svc) == (True, False)


async def test_new_passport_row_arm() -> None:
    svc = _service(events_after=[], passports_after=45)
    assert await _outcome(svc) == (True, False)


async def test_no_outcome() -> None:
    svc = _service(events_after=[])
    assert await _outcome(svc) == (False, False)


async def test_outcome_sent_payload_exposed() -> None:
    # Task 3 (1d): the newest SENT_TO_LAB payload rides the outcome so the
    # adapter can cross-check it against the confirm's [[FACTS:]] line.
    early = _event(1, EventType.SENT_TO_LAB, {"appointment_date": "2026-07-05"})
    newest = _event(2, EventType.SENT_TO_LAB, {"appointment_date": "2026-07-06"})
    svc = _service(events_after=[early, newest])
    snap = await svc.take_snapshot(101)
    result = await svc.outcome(101, snap)
    assert result.sent is True
    assert result.sent_payload == {"appointment_date": "2026-07-06"}


async def test_outcome_sent_payload_none_when_not_sent() -> None:
    svc = _service(events_after=[_event(1, EventType.CONTACT_LINK_SUSPECTED)])
    snap = await svc.take_snapshot(101)
    result = await svc.outcome(101, snap)
    assert result.ok is True and result.sent is False
    assert result.sent_payload is None


async def test_pre_snapshot_event_does_not_count() -> None:
    # Strictly NEWER than the snapshot: an event with id == max_event_id is
    # the pre-existing one, not a fresh outcome (kills a `>` → `>=` mutant).
    events = AsyncMock()
    old = _event(5, EventType.SENT_TO_LAB)
    events.get_for_contact.side_effect = [[old], [old]]
    program = AsyncMock()
    program.get_program_type.side_effect = [None, None]
    passports = AsyncMock()
    passports.max_id_for_contact.side_effect = [44, 44]
    svc = ProducerOutcomeService(events=events, program=program, passports=passports)
    snap = await svc.take_snapshot(101)
    result = await svc.outcome(101, snap)
    assert result.ok is False


async def test_outcome_close_arm() -> None:
    # C15: a close/pending confirm verifies through its own event arm.
    svc = _service(events_after=[_event(1, EventType.ACTION_CANCELLED)])
    snap = await svc.take_snapshot(101)
    result = await svc.outcome(101, snap)
    assert result.ok is True and result.sent is False


async def test_outcome_identity_pending_arm() -> None:
    # fix-3: identity answers are NOT confirm-gated — like PARTNER_MESSAGES_SEEN
    # they must not fake an outcome, so the pending event is no longer an arm.
    svc = _service(events_after=[_event(1, EventType.IDENTITY_CHECK_PENDING)])
    snap = await svc.take_snapshot(101)
    result = await svc.outcome(101, snap)
    assert result.ok is False


async def test_partner_messages_seen_is_not_an_outcome() -> None:
    # C15: deliberately NOT an arm — not confirm-gated, would fake an outcome.
    svc = _service(events_after=[_event(1, EventType.PARTNER_MESSAGES_SEEN)])
    snap = await svc.take_snapshot(101)
    result = await svc.outcome(101, snap)
    assert result.ok is False


async def test_manager_deliver_event_arm() -> None:
    # fix-4 §4.1 DB arm: a delivered girl-bound lab question IS an outcome.
    svc = _service(
        events_after=[_event(1, EventType.LAB_MESSAGE, {"direction": "manager"})]
    )
    assert await _outcome(svc) == (True, False)


async def test_lab_direction_message_is_not_an_outcome() -> None:
    # The receive loop writes lab-direction rows concurrently and they are
    # NOT confirm-gated — they must not fake an outcome (grill §5.7).
    svc = _service(
        events_after=[_event(1, EventType.LAB_MESSAGE, {"direction": "lab"})]
    )
    ok, _sent = await _outcome(svc)
    assert ok is False


async def test_pre_snapshot_manager_deliver_does_not_count() -> None:
    # Mirrors test_pre_snapshot_event_does_not_count (:96): the SAME event
    # visible at snapshot time is not a fresh outcome.
    events = AsyncMock()
    old = _event(5, EventType.LAB_MESSAGE, {"direction": "manager"})
    events.get_for_contact.side_effect = [[old], [old]]
    program = AsyncMock()
    program.get_program_type.side_effect = [None, None]
    passports = AsyncMock()
    passports.max_id_for_contact.side_effect = [44, 44]
    svc = ProducerOutcomeService(events=events, program=program, passports=passports)
    snap = await svc.take_snapshot(101)
    result = await svc.outcome(101, snap)
    assert result.ok is False
