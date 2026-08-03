"""EventCandidateLabSink — the potential-side adapter of the reverse port
(1d §D-4.1): real-DB event writes, C17 idempotency, C12 reply pairing."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest
from aiogram.exceptions import TelegramBadRequest
from structlog.testing import capture_logs

from apps.potential.adapters.lab_sink import EventCandidateLabSink
from apps.potential.models.enums import EventType
from apps.potential.repositories.candidate_events_repo import (
    CandidateEventsRepository,
)
from apps.potential.services.thread_notify import ThreadNotifier
from db.migrate import run_migrations
from tests.conftest import create_test_contact_pg

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


async def _seed_contact(pool: asyncpg.Pool) -> int:
    await run_migrations(pool)
    contact = await create_test_contact_pg(pool, name="Sink Girl")
    return contact.id


async def _events_of(
    pool: asyncpg.Pool, contact_id: int, event_type: EventType
) -> list:  # type: ignore[type-arg]
    evs = await CandidateEventsRepository(pool).get_for_contact(contact_id)
    return [e for e in evs if e.event_type == event_type]


async def _blood_type_of(pool: asyncpg.Pool, contact_id: int) -> str | None:
    val: str | None = await pool.fetchval(
        "SELECT blood_type FROM call_bot.contacts WHERE id = $1", contact_id
    )
    return val


async def test_blood_type_verified_updates_contact_and_writes_event(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    # ф3 §4.5: a confident read overwrites contacts.blood_type + writes an audit
    # event carrying the value + the source file.
    cid = await _seed_contact(test_pool)
    sink = EventCandidateLabSink(test_pool)

    await sink.blood_type_verified(contact_id=cid, value="III-", file_id="F")

    assert await _blood_type_of(test_pool, cid) == "III-"
    evs = await _events_of(test_pool, cid, EventType.BLOOD_TYPE_VERIFIED)
    assert len(evs) == 1
    assert evs[0].payload == {"value": "III-", "file_id": "F"}


async def test_blood_type_verified_idempotent_same_value(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    # Same value twice → contact updated, exactly ONE audit event (a poller replay
    # must not spam the trail). A DIFFERENT value → re-update + a new event.
    cid = await _seed_contact(test_pool)
    sink = EventCandidateLabSink(test_pool)

    await sink.blood_type_verified(contact_id=cid, value="III-", file_id="F1")
    await sink.blood_type_verified(contact_id=cid, value="III-", file_id="F2")
    evs = await _events_of(test_pool, cid, EventType.BLOOD_TYPE_VERIFIED)
    assert len(evs) == 1  # same value → deduped
    assert await _blood_type_of(test_pool, cid) == "III-"

    await sink.blood_type_verified(contact_id=cid, value="IV+", file_id="F3")
    evs2 = await _events_of(test_pool, cid, EventType.BLOOD_TYPE_VERIFIED)
    assert len(evs2) == 2  # a genuine re-read is a real fact
    assert await _blood_type_of(test_pool, cid) == "IV+"


async def test_lab_came_writes_event(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    cid = await _seed_contact(test_pool)
    sink = EventCandidateLabSink(test_pool)

    await sink.lab_came(contact_id=cid, send_id=5, came_on=date(2026, 7, 6))

    came = await _events_of(test_pool, cid, EventType.LAB_CAME)
    assert len(came) == 1
    assert came[0].payload == {"send_id": 5, "came_on": "2026-07-06"}


async def test_double_write_skipped_idempotent(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    # C17: a poller replay re-reports the same milestone — one row only.
    cid = await _seed_contact(test_pool)
    sink = EventCandidateLabSink(test_pool)

    await sink.lab_came(contact_id=cid, send_id=5, came_on=date(2026, 7, 6))
    with capture_logs() as logs:
        await sink.lab_came(contact_id=cid, send_id=5, came_on=date(2026, 7, 6))

    came = await _events_of(test_pool, cid, EventType.LAB_CAME)
    assert len(came) == 1
    assert any(e["event"] == "lab_sink_skipped_duplicate" for e in logs)


async def test_no_show_and_collected_write_events(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    cid = await _seed_contact(test_pool)
    sink = EventCandidateLabSink(test_pool)

    await sink.lab_no_show(contact_id=cid, send_id=5, on_date=date(2026, 7, 7))
    await sink.analyses_collected(
        contact_id=cid,
        send_id=5,
        collected_on=date(2026, 7, 8),
        deviations=[
            {
                "panel_item": "tsh",
                "name": "ТТГ",
                "value": "9.1",
                "unit": "мкМЕ/мл",
                "reference": "0.4–4.0",
                "flag": "above",
            }
        ],
    )

    no_show = await _events_of(test_pool, cid, EventType.LAB_NO_SHOW)
    assert no_show[0].payload == {"send_id": 5, "on_date": "2026-07-07"}
    collected = await _events_of(test_pool, cid, EventType.ANALYSES_COLLECTED)
    assert collected[0].payload["collected_on"] == "2026-07-08"
    assert collected[0].payload["deviations"][0]["flag"] == "above"


async def test_lab_message_resolves_reply_event(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    # C12: the lab's native reply pairs to the manager's question through the
    # posted topic message_id recorded by deliver_to_topic.
    cid = await _seed_contact(test_pool)
    repo = CandidateEventsRepository(test_pool)
    question_id = await repo.append(
        contact_id=cid,
        event_type=EventType.LAB_MESSAGE,
        payload={
            "direction": "manager",
            "section": "analyses",
            "send_id": 5,
            "text_uz": "Savol?",
            "topic_message_id": 333,
        },
        created_by=77,
    )
    sink = EventCandidateLabSink(test_pool)

    await sink.lab_message(
        contact_id=cid,
        send_id=5,
        text_uz="Javob",
        text_ru="Ответ",
        file_ids=[],
        reply_to_message_id=333,
        created_by=9,
    )

    lab_msgs = [
        e
        for e in await _events_of(test_pool, cid, EventType.LAB_MESSAGE)
        if e.payload.get("direction") == "lab"
    ]
    assert len(lab_msgs) == 1
    assert lab_msgs[0].payload["reply_to_event_id"] == question_id
    assert lab_msgs[0].payload["section"] == "analyses"
    assert lab_msgs[0].created_by == 9


async def test_lab_message_no_reply_is_free_note(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    cid = await _seed_contact(test_pool)
    sink = EventCandidateLabSink(test_pool)

    await sink.lab_message(
        contact_id=cid,
        send_id=None,
        text_uz="Eslatma",
        text_ru="Заметка",
        file_ids=["f-1"],
    )

    lab_msgs = await _events_of(test_pool, cid, EventType.LAB_MESSAGE)
    assert len(lab_msgs) == 1
    assert "reply_to_event_id" not in lab_msgs[0].payload
    assert lab_msgs[0].payload["file_ids"] == ["f-1"]
    assert lab_msgs[0].payload["send_id"] is None


async def test_analyses_collected_fires_doctor_dispatch(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    # ф4: a wired sink fires the supervised f&f conveyor dispatch after «собрано».
    from unittest.mock import AsyncMock

    from apps.potential.services.doctor_dispatch import (
        DoctorDispatchService,
        drain_pending_dispatch_tasks,
    )

    cid = await _seed_contact(test_pool)
    await test_pool.execute(
        "UPDATE call_bot.contacts SET program_type='surrogate' WHERE id=$1", cid
    )
    dispatcher = AsyncMock()
    from libs.doctor_link import DispatchResult

    dispatcher.dispatch_case.return_value = DispatchResult(
        case_id=1, doctor_id=2, round_no=1, duty="surrogate_verdict", slots=()
    )
    svc = DoctorDispatchService(test_pool, dispatcher)
    sink = EventCandidateLabSink(test_pool, doctor_dispatch=svc)

    await sink.analyses_collected(
        contact_id=cid, send_id=10, collected_on=date(2026, 7, 10), deviations=[]
    )
    await drain_pending_dispatch_tasks()
    dispatcher.dispatch_case.assert_awaited_once()


async def test_analyses_collected_without_dispatch_stays_inert(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    # C14: a None-wired sink behaves exactly as before — no dispatch, no error.
    cid = await _seed_contact(test_pool)
    sink = EventCandidateLabSink(test_pool)
    await sink.analyses_collected(
        contact_id=cid, send_id=10, collected_on=date(2026, 7, 10), deviations=[]
    )
    evs = await _events_of(test_pool, cid, EventType.ANALYSES_COLLECTED)
    assert len(evs) == 1


async def test_ask_lab_reply_closes_the_question_end_to_end(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    """Post-work (reviewer fan-out): the T12 chain — ask event, real reply
    resolution, question fold — was tested per-hop with three DIFFERENT fixture
    shapes, so a seam mismatch (e.g. deliver returning a different message id,
    or the ask payload drifting from what the fold reads) would pass every
    layer green. This walks the real DB shape end to end: the EXACT payload
    `_run_ask_lab` writes, the real `lab_message` resolver, the real fold."""
    from apps.potential.mcp_producer_tools import _LAB_ASK_QUESTION
    from apps.potential.services.track_state.question_state import (
        QuestionPerformer,
        QuestionStateKind,
        compute_question_state,
    )

    cid = await _seed_contact(test_pool)
    repo = CandidateEventsRepository(test_pool)
    ask_id = await repo.append(
        contact_id=cid,
        event_type=EventType.LAB_MESSAGE,
        payload={
            "dialog_id": None,
            "direction": "manager",
            "section": "analyses",
            "send_id": 5,
            "lab_id": 1,
            "text_ru": "Какая пробирка нужна?",
            "text_uz": "Qaysi probirka kerak?",
            "sender_name": "Зухра",
            "file_ids": [],
            "topic_message_id": 333,
            "question": dict(_LAB_ASK_QUESTION),
        },
        created_by=77,
    )
    open_q = compute_question_state(await repo.get_for_contact(cid)).for_performer(
        QuestionPerformer.LAB
    )
    assert open_q.kind is QuestionStateKind.OPEN
    assert open_q.ask_event_id == ask_id

    sink = EventCandidateLabSink(test_pool)
    await sink.lab_message(
        contact_id=cid,
        send_id=5,
        text_uz="Binafsha, EDTA",
        text_ru="Фиолетовая, ЭДТА",
        file_ids=[],
        reply_to_message_id=333,
        created_by=9,
    )

    closed = compute_question_state(await repo.get_for_contact(cid)).for_performer(
        QuestionPerformer.LAB
    )
    assert closed.kind is QuestionStateKind.ALLOWED
    assert closed.answer_ru == "Фиолетовая, ЭДТА"


async def test_analysis_accepted_writes_one_milestone_per_send(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # §4.1: the FIRST accept of a send is the boundary; every later accept of
    # the SAME send is a self-heal no-op.
    cid = await _seed_contact(test_pool)
    sink = EventCandidateLabSink(test_pool)

    await sink.analysis_accepted(
        contact_id=cid, send_id=7, panel_item="cbc_esr", accepted_on=date(2026, 8, 1)
    )
    await sink.analysis_accepted(
        contact_id=cid, send_id=7, panel_item="hiv", accepted_on=date(2026, 8, 2)
    )

    evs = await _events_of(test_pool, cid, EventType.ANALYSIS_ACCEPTED)
    assert len(evs) == 1
    assert evs[0].payload == {
        "send_id": 7,
        "panel_item": "cbc_esr",
        "accepted_on": "2026-08-01",
    }


async def test_a_second_send_gets_its_own_milestone(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    cid = await _seed_contact(test_pool)
    sink = EventCandidateLabSink(test_pool)

    await sink.analysis_accepted(
        contact_id=cid, send_id=7, panel_item="hiv", accepted_on=date(2026, 8, 1)
    )
    await sink.analysis_accepted(
        contact_id=cid, send_id=8, panel_item="hiv", accepted_on=date(2026, 8, 3)
    )

    evs = await _events_of(test_pool, cid, EventType.ANALYSIS_ACCEPTED)
    assert [e.payload["send_id"] for e in evs] == [7, 8]


async def test_the_first_accept_repaints_the_open_card_once(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # fix-3 §4.8: the sink is a candidate_events write path, so the manager's
    # open card repaints — and only on the non-duplicate write.
    cid = await _seed_contact(test_pool)
    mirror = MagicMock()
    sink = EventCandidateLabSink(test_pool, mirror=mirror)

    await sink.analysis_accepted(
        contact_id=cid, send_id=7, panel_item="hiv", accepted_on=date(2026, 8, 1)
    )
    await sink.analysis_accepted(
        contact_id=cid, send_id=7, panel_item="cbc_esr", accepted_on=date(2026, 8, 1)
    )

    assert mirror.fire.call_count == 1


async def test_lab_channel_closed_strips_the_thread_and_kills_its_links(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    """lab-one §4.3: her lab topic was swept, so [Ответить] must stop offering
    to write into it. The girl's history is untouched — no event is written."""
    cid = await _seed_contact(test_pool)
    await test_pool.execute(
        "UPDATE call_bot.contacts SET assigned_to = $2 WHERE id = $1", cid, 777
    )
    bot = AsyncMock()
    session = AsyncMock()
    session.get_thread_msg_id.return_value = 4242
    links = AsyncMock()
    notifier = ThreadNotifier(
        test_pool, bot=bot, session=session, links=links, domain="d"
    )
    sink = EventCandidateLabSink(test_pool, threads=notifier)

    await sink.lab_channel_closed(contact_id=cid, send_id=9)

    bot.edit_message_reply_markup.assert_awaited_once_with(
        chat_id=777, message_id=4242, reply_markup=None
    )
    links.kill_conversation.assert_awaited_once_with(f"777:{cid}:lab")
    assert await CandidateEventsRepository(test_pool).get_for_contact(cid) == []


async def test_lab_channel_closed_degrades_when_telegram_refuses(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    cid = await _seed_contact(test_pool)
    await test_pool.execute(
        "UPDATE call_bot.contacts SET assigned_to = $2 WHERE id = $1", cid, 778
    )
    bot = AsyncMock()
    bot.edit_message_reply_markup.side_effect = TelegramBadRequest(
        method=MagicMock(), message="message to edit not found"
    )
    session = AsyncMock()
    session.get_thread_msg_id.return_value = 4242
    notifier = ThreadNotifier(
        test_pool, bot=bot, session=session, links=AsyncMock(), domain="d"
    )
    sink = EventCandidateLabSink(test_pool, threads=notifier)

    await sink.lab_channel_closed(contact_id=cid, send_id=9)  # must not raise


async def test_lab_channel_closed_without_a_notifier_is_a_noop(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    cid = await _seed_contact(test_pool)
    await EventCandidateLabSink(test_pool).lab_channel_closed(contact_id=cid, send_id=9)
