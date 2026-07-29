"""Change 17 — an incoming message actually REACHES the manager.

fix-2 built the whole correspondence thread (renderer, buttons, file links, badge,
fold) and shipped it unreachable: `post_thread_fresh` had no production caller, so
the lab's answer landed in the event store and the manager saw a number on a button
and nothing else. T18 had already deleted the inbox flow it replaced. This is what
posts it.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.thread_notify import ThreadNotifier
from apps.potential.services.track_state.conversation_state import (
    ConversationPerformer,
)


def _lab_msg(eid: int) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=7,
        event_type=EventType.LAB_MESSAGE,
        payload={
            "direction": "lab",
            "section": "analyses",
            "text_ru": "Результаты будут завтра к обеду",
            "text_uz": "Natijalar ertaga tushga tayyor",
            "file_ids": [],
            "performer": ConversationPerformer.LAB.value,
        },
        created_at=datetime(2026, 8, 9, 6, 0, tzinfo=UTC),
        created_by=0,
    )


def _notifier(
    *, assigned_to: int | None, events: list[CandidateEvent]
) -> tuple[ThreadNotifier, Any]:
    pool = MagicMock()
    pool.fetchval = AsyncMock(return_value=assigned_to)
    reader = MagicMock()
    reader.get_for_contact = AsyncMock(return_value=events)
    bot = MagicMock()
    bot.send_message = AsyncMock(return_value=MagicMock(message_id=555))
    session = MagicMock()
    session.get_thread_msg_id = AsyncMock(return_value=None)
    session.save_thread_msg_id = AsyncMock()
    session.clear_thread_msg_id = AsyncMock()
    session.track_cleanup_msg_id = AsyncMock()
    links = MagicMock()
    links.create = AsyncMock(return_value="tok")
    notifier = ThreadNotifier(
        pool,
        bot=bot,
        session=session,
        links=links,
        domain="example.test",
    )
    notifier._events = reader
    return notifier, bot


async def test_an_incoming_message_posts_the_thread_to_her_manager() -> None:
    notifier, bot = _notifier(assigned_to=4242, events=[_lab_msg(10)])

    await notifier.notify(contact_id=7, performer=ConversationPerformer.LAB)

    bot.send_message.assert_awaited_once()
    kwargs = bot.send_message.await_args.kwargs
    assert kwargs["chat_id"] == 4242
    assert "Результаты будут завтра" in kwargs["text"]
    assert kwargs["reply_markup"] is not None  # [Ответить] / [Прочитано]


async def test_a_girl_with_no_manager_is_logged_not_crashed() -> None:
    """An unassigned girl must not raise inside a sink's fire-and-forget."""
    notifier, bot = _notifier(assigned_to=None, events=[_lab_msg(10)])

    await notifier.notify(contact_id=7, performer=ConversationPerformer.LAB)

    bot.send_message.assert_not_awaited()


async def test_an_empty_round_posts_nothing() -> None:
    notifier, bot = _notifier(assigned_to=4242, events=[])

    await notifier.notify(contact_id=7, performer=ConversationPerformer.LAB)

    bot.send_message.assert_not_awaited()


@pytest.mark.parametrize(
    "performer",
    [
        ConversationPerformer.LAB,
        ConversationPerformer.DOCTOR_1ST,
        ConversationPerformer.DOCTOR_2ND,
    ],
)
async def test_every_performer_has_a_lane(
    performer: ConversationPerformer,
) -> None:
    """One notifier serves all three — the performer only picks the lane."""
    ev = _lab_msg(10)
    ev.payload["performer"] = performer.value
    notifier, bot = _notifier(assigned_to=4242, events=[ev])

    await notifier.notify(contact_id=7, performer=performer)

    bot.send_message.assert_awaited_once()


async def test_the_lab_sink_fires_the_notifier() -> None:
    """The wiring itself — this is what was missing.

    fix-2 built the thread and shipped it unwired, so the lab's answer reached
    the manager as a badge number and nothing else. Asserting the notifier is
    CALLED (not merely that it works when called) is what stops that returning.
    """
    from unittest.mock import patch

    from apps.potential.adapters.lab_sink import EventCandidateLabSink

    pool = MagicMock()
    pool.fetchval = AsyncMock(return_value=1)
    pool.execute = AsyncMock()
    notifier = MagicMock(spec=ThreadNotifier)
    sink = EventCandidateLabSink(pool, threads=notifier)

    with patch(
        "apps.potential.adapters.lab_sink.fire_thread_notify"
    ) as fired:
        await sink.lab_message(
            contact_id=7,
            send_id=3,
            text_uz="Natijalar tayyor",
            text_ru="Результаты готовы",
            file_ids=[],
        )

    fired.assert_called_once()
    assert fired.call_args.kwargs["contact_id"] == 7
    assert fired.call_args.kwargs["performer"] is ConversationPerformer.LAB


async def test_the_doctor_sink_fires_the_notifier_only_toward_the_manager() -> None:
    """A message to the LAB has no thread of hers — only the manager lane posts."""
    from unittest.mock import patch

    from apps.potential.adapters.doctor_sink import EventCandidateDoctorSink

    pool = MagicMock()
    pool.fetchval = AsyncMock(side_effect=[None, 99])  # no dup, then the new id
    notifier = MagicMock(spec=ThreadNotifier)
    sink = EventCandidateDoctorSink(pool, dispatch=MagicMock(), threads=notifier)

    with patch(
        "apps.potential.adapters.doctor_sink.fire_thread_notify"
    ) as fired:
        await sink.doctor_message(
            contact_id=7,
            recipient="manager",
            case_id=1,
            doctor_id=2,
            text_ru="Посмотрел, всё в порядке",
            text_uz="",
            sender_name="Наталья Николаевна",
            file_ids=[],
            topic_message_id=0,
            group_key=1,
            performer=ConversationPerformer.DOCTOR_1ST.value,
            answers_event_id=None,
            dialog_id=None,
            created_by=555,
        )

    fired.assert_called_once()
    assert fired.call_args.kwargs["performer"] is ConversationPerformer.DOCTOR_1ST
