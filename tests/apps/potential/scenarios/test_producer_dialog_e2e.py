"""E2E — the buttonless brain-conducted producer (1c §4.4, fix-3 §4.6).

Happy path: open card → 🧪 → type the request → the mocked brain CALLS the real
`send_to_lab` on its compose turn (validated + STAGED, nothing committed) and
answers with a confirm + [[CONFIRM]] → ✅ → CODE executes the staged action
with the process manager DEAD (real services + real PG underneath) → lab board
photo hits the mock server, SENT_TO_LAB persisted, dialog collapses to the main
card. Stale path: a ✅ with nothing staged says «сессия устарела» and writes
nothing."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from datetime import date
from typing import Any

import asyncpg
import pytest
import structlog.testing

from apps.potential.features.potential_pipeline.callbacks import (
    AnalysesMenuAction,
    AnalysesMenuSub,
    PotListOpen,
)
from apps.potential.models.enums import EventType
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.candidate_events_repo import (
    CandidateEventsRepository,
)
from apps.potential.repositories.passport_repo import PassportRepository
from db.migrate import run_migrations
from libs.files.capture import FileCaptureService
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.llm.engine.claude_process_manager import StreamEvent
from libs.llm.mcp.registry import all_tools
from libs.templates.flows import FlowPrompts
from libs.templates.main_keyboard import TabSwitch
from libs.vision.prefetch import VisionPrefetchService

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

_TID = 70_007


def _confirm_reply() -> str:
    # fix-3 §4.6: the confirm describes what the tool already STAGED — the
    # [[FACTS:]] cross-check died with the model turn on this surface.
    return "Отправляю **Анну** в Zilola на 2026-07-10.\n[[CONFIRM]]"


async def _seed_lab(pool: asyncpg.Pool) -> int:
    await pool.execute("DELETE FROM call_bot.lab_partner_operators")
    await pool.execute("DELETE FROM call_bot.lab_partners")
    lab_id: int = await pool.fetchval(
        """
        INSERT INTO call_bot.lab_partners
            (name, address, language, group_id)
        VALUES ('Zilola', 'Ташкент', 'uz', -1001234567)
        RETURNING id
        """
    )
    # T24: a lab reaches the registry only once it has a room row.
    await pool.execute(
        "DELETE FROM call_bot.rooms WHERE owner_kind = 'lab' AND owner_id = $1",
        lab_id,
    )
    await pool.execute(
        """
        INSERT INTO call_bot.rooms (owner_kind, owner_id, language, group_id)
        VALUES ('lab', $1, 'uz', -1001234567)
        """,
        lab_id,
    )
    return lab_id


async def _seed_active_send(pool: asyncpg.Pool, *, contact_id: int, lab_id: int) -> int:
    """A live lab send + its SENT_TO_LAB event — fix-3 §4.19: a delivery needs
    the girl's own topic, and her topic is born with the dispatch."""
    from apps.lab.models.enums import LabProgram
    from apps.lab.models.snapshot import build_initial_snapshot

    snapshot = build_initial_snapshot(LabProgram.SURROGATE, "ANNA P").model_dump(
        mode="json"
    )
    send_id: int = await pool.fetchval(
        """
        INSERT INTO call_bot.lab_sends
            (lab_id, program, passport_file_id, contact_id, appointment_date,
             topic_thread_id, snapshot)
        VALUES ($1, 'surrogate', 'pX', $2, current_date, 4242, $3) RETURNING id
        """,
        lab_id,
        contact_id,
        snapshot,
    )
    await CandidateEventsRepository(pool).append(
        contact_id=contact_id,
        event_type=EventType.SENT_TO_LAB,
        payload={
            "appointment_date": date.today().isoformat(),
            "send_id": send_id,
            "lab_id": lab_id,
            "full_ru": "",
            "full_uz": "",
        },
        created_by=_TID,
    )
    return send_id


async def _seed_girl(pool: asyncpg.Pool) -> tuple[int, int]:
    from tests.conftest import create_test_contact_pg

    contact = await create_test_contact_pg(pool, name="Анна Producer E2E")
    await pool.execute(
        "UPDATE call_bot.contacts SET status = 'hot', assigned_to = $1, "
        "pipeline_added_at = now() WHERE id = $2",
        _TID,
        contact.id,
    )
    await pool.execute(
        """
        INSERT INTO call_bot.contact_phones (contact_id, phone, is_primary)
        VALUES ($1, '998901112233', true)
        """,
        contact.id,
    )
    repo = CandidateEventsRepository(pool)
    await repo.append(
        contact_id=contact.id,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={},
        created_by=_TID,
    )
    passport_id = await PassportRepository(pool).insert(
        contact_id=contact.id,
        surname="KARIMOVA",
        given_name="ANNA",
        patronymic=None,
        dob=date(2000, 1, 2),
        passport_no="AB1234567",
        doc_type="international",
        mrz=None,
        telegram_file_id="tg-passport-e2e",
        file_row_id=None,
        created_by=_TID,
    )
    return contact.id, passport_id


def _brain(*, lab_id: int, stage: bool) -> Any:
    """The mocked manager-operator. On its COMPOSE turn it calls the REAL
    `send_to_lab`, which validates everything and stages the action (fix-3
    §4.6), then shows the confirm. There is no CONFIRMED turn any more — the
    press is code."""

    async def _send(chat_id: int, prompt: str, **kw: Any) -> AsyncIterator[StreamEvent]:
        await asyncio.sleep(0)
        if stage:
            tool = next(t for t in all_tools() if t.name == "send_to_lab")
            out = await tool.run(
                {
                    "lab_id": lab_id,
                    "program": "surrogate",
                    "appointment_date": "2026-07-10",
                    "full_ru": "сдаёт на суррогатство",
                    "full_uz": "",
                },
                kw["tool_context"],
            )
            assert "staged:" in out["content"][0]["text"], out
        yield StreamEvent(kind="end", text=_confirm_reply())

    return _send


async def _enter_dialog_and_type(e2e_bot: Any, contact_id: int) -> None:
    await e2e_bot.send_message("/start")
    await e2e_bot.click_button(TabSwitch(to="potential").pack())
    await e2e_bot.click_button(PotListOpen(contact_id=contact_id).pack())
    await e2e_bot.click_button(
        AnalysesMenuSub(action=AnalysesMenuAction.ANALYSES).pack()
    )
    await e2e_bot.send_message("сдаёт на суррогатство завтра")


async def test_producer_happy_path_sends_to_lab(  # type: ignore[no-untyped-def]
    e2e_bot,
    seeded_trainee,
    test_pool: asyncpg.Pool,
) -> None:
    del seeded_trainee
    await run_migrations(test_pool)
    lab_id = await _seed_lab(test_pool)
    contact_id, _passport_id = await _seed_girl(test_pool)

    container = e2e_bot.dispatcher["dishka_container"]
    pm = await container.get(NormalizerProcessManager)
    pm.send = _brain(lab_id=lab_id, stage=True)
    pm.is_alive = lambda _tid: True

    await _enter_dialog_and_type(e2e_bot, contact_id)
    # the brain's confirm card is on screen with [✅ Подтверждаю]
    convo = e2e_bot.get_conversation()
    assert any("Отправляю" in (m.text or "") for m in convo), [m.text for m in convo]
    # nothing is committed until the press
    assert (
        await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.candidate_events "
            "WHERE contact_id = $1 AND event_type = 'sent_to_lab'",
            contact_id,
        )
        == 0
    )

    # fix-3 §4.6: the press must not need the model at all — kill it first.
    async def _dead(*_a: Any, **_kw: Any) -> AsyncIterator[StreamEvent]:
        raise AssertionError("the ✅ press must not run a model turn")
        yield  # pragma: no cover  — makes this an async generator

    pm.send = _dead
    await e2e_bot.click_button(FlowStepCb(step=FlowStepAction.CONFIRM).pack())

    # 1. the SENT_TO_LAB event row exists with the full payload
    row = await test_pool.fetchrow(
        """
        SELECT payload FROM call_bot.candidate_events
        WHERE contact_id = $1 AND event_type = 'sent_to_lab'
        """,
        contact_id,
    )
    assert row is not None
    # 2. the lab board got her card (real SendService → mock server). queue №10:
    # the card is a rich message whose FIRST block carries the passport, so the
    # wire call is sendRichMessage, not sendPhoto.
    cards = e2e_bot._server.tracker.get_send_rich_message_requests()
    assert any(str(p.data.get("chat_id")) == "-1001234567" for p in cards), (
        "lab board card missing"
    )
    # 3. the send row is linked to the contact (mig lab/003)
    send_contact = await test_pool.fetchval(
        "SELECT contact_id FROM call_bot.lab_sends ORDER BY id DESC LIMIT 1"
    )
    assert send_contact == contact_id
    # 4. the dialog collapsed back to the main card (the 🧪 track line is on
    # the LAST visible bot message — the fresh anchor)
    last_bot = e2e_bot.get_bot_messages()[-1]
    assert "🧪" in (last_bot.text or ""), last_bot.text
    # 5. ф2 (S2 frame half): the framed dialog left ONE confirmed brain_dialogs
    # row. Engine turns are ABSENT here BY DESIGN — the manager is an AsyncMock,
    # so only the frame open/close writes; the ≥4-turn proof lives in Task 8's
    # real-engine integration test. Drain so the enqueued close UPDATE lands.
    from libs.llm.capture.recorder import DialogRecorder

    await (await container.get(DialogRecorder)).drain()
    drow = await test_pool.fetchrow(
        "SELECT surface, outcome, flow_run_id FROM call_bot.brain_dialogs"
        " ORDER BY id DESC LIMIT 1"
    )
    assert drow is not None
    assert drow["surface"] == "manager_analyses"
    assert drow["outcome"] == "confirmed"
    assert drow["flow_run_id"]  # the FSM-persisted uuid, non-empty


async def test_a_press_with_nothing_staged_is_honest(  # type: ignore[no-untyped-def]
    e2e_bot,
    seeded_trainee,
    test_pool: asyncpg.Pool,
) -> None:
    """fix-3 §4.6: the brain showed a confirm but staged nothing (a restarted
    engine, a brain that forgot the tool). The press says «сессия устарела»,
    writes nothing, and never pretends it worked."""
    del seeded_trainee
    await run_migrations(test_pool)
    lab_id = await _seed_lab(test_pool)
    contact_id, _passport_id = await _seed_girl(test_pool)

    container = e2e_bot.dispatcher["dishka_container"]
    pm = await container.get(NormalizerProcessManager)
    pm.send = _brain(lab_id=lab_id, stage=False)  # confirm shown, nothing staged
    pm.is_alive = lambda _tid: True

    await _enter_dialog_and_type(e2e_bot, contact_id)
    with structlog.testing.capture_logs() as logs:
        await e2e_bot.click_button(FlowStepCb(step=FlowStepAction.CONFIRM).pack())
    assert any(e["event"] == "producer_press_nothing_staged" for e in logs), [
        e["event"] for e in logs
    ]
    count = await test_pool.fetchval(
        """
        SELECT count(*) FROM call_bot.candidate_events
        WHERE contact_id = $1 AND event_type = 'sent_to_lab'
        """,
        contact_id,
    )
    assert count == 0


def _refused_deliver_brain() -> Any:
    """The compose turn calls deliver_to_topic for a girl with NO send — the
    tool refuses, and the brain relays that instead of showing a confirm."""

    async def _send(chat_id: int, prompt: str, **kw: Any) -> AsyncIterator[StreamEvent]:
        await asyncio.sleep(0)
        tool = next(t for t in all_tools() if t.name == "deliver_to_topic")
        out = await tool.run(
            {"text_uz": "Savol bor?", "text_ru": "Вопрос"}, kw["tool_context"]
        )
        assert "refused" in out["content"][0]["text"], out
        yield StreamEvent(kind="end", text="Её ещё не отправили в лабораторию.")

    return _send


def _deliver_brain() -> Any:
    """The compose turn calls the REAL deliver_to_topic, which validates and
    STAGES it (fix-3 §4.6); the ✅ press runs it in the background."""

    async def _send(chat_id: int, prompt: str, **kw: Any) -> AsyncIterator[StreamEvent]:
        await asyncio.sleep(0)
        tool = next(t for t in all_tools() if t.name == "deliver_to_topic")
        # fix-3 §4.19: ONE destination — her own topic, resolved from her live
        # send. The model names neither a lab nor a general flag any more.
        args: dict[str, Any] = {"text_uz": "Savol bor?", "text_ru": "Вопрос"}
        out = await tool.run(args, kw["tool_context"])
        assert "staged:" in out["content"][0]["text"], out
        yield StreamEvent(
            kind="end",
            text="Передаю вопрос лаборатории.\n[[TOAST: Отправляю…]]\n[[CONFIRM]]",
        )

    return _send


async def test_deliver_girl_bound_confirm_no_banner(  # type: ignore[no-untyped-def]
    e2e_bot,
    seeded_trainee,
    test_pool: asyncpg.Pool,
) -> None:
    # Writes LAB_MESSAGE(direction=manager) → the Task 8 DB arm → collapse,
    # no banner, no brain_dialog_outcome_missing (was F-2A-2 live).
    del seeded_trainee
    await run_migrations(test_pool)
    lab_id = await _seed_lab(test_pool)
    contact_id, _pid = await _seed_girl(test_pool)

    container = e2e_bot.dispatcher["dishka_container"]
    pm = await container.get(NormalizerProcessManager)
    await _seed_active_send(test_pool, contact_id=contact_id, lab_id=lab_id)
    pm.send = _deliver_brain()
    pm.is_alive = lambda _tid: True

    await _enter_dialog_and_type(e2e_bot, contact_id)
    await e2e_bot.click_button(FlowStepCb(step=FlowStepAction.CONFIRM).pack())

    row = await test_pool.fetchrow(
        "SELECT payload FROM call_bot.candidate_events "
        "WHERE contact_id = $1 AND event_type = 'lab_message'",
        contact_id,
    )
    assert row is not None
    # test_pool has the JSONB codec (_init_connection) → payload is already a
    # dict; do NOT json.loads it (that crashes on a dict).
    assert row["payload"]["direction"] == "manager"
    for msg in e2e_bot.get_conversation():
        assert FlowPrompts.brain_could_not_process() not in (msg.text or "")


async def test_deliver_before_the_dispatch_is_refused_and_writes_nothing(  # type: ignore[no-untyped-def]
    e2e_bot,
    seeded_trainee,
    test_pool: asyncpg.Pool,
) -> None:
    # fix-3 §4.19 (item t): with General closed, a girl who has no send has no
    # destination — the tool refuses on the COMPOSE turn, so nothing is staged
    # and the press has nothing to commit.
    del seeded_trainee
    await run_migrations(test_pool)
    await _seed_lab(test_pool)
    contact_id, _pid = await _seed_girl(test_pool)

    container = e2e_bot.dispatcher["dishka_container"]
    pm = await container.get(NormalizerProcessManager)
    pm.send = _refused_deliver_brain()
    pm.is_alive = lambda _tid: True

    await _enter_dialog_and_type(e2e_bot, contact_id)

    count = await test_pool.fetchval(
        "SELECT count(*) FROM call_bot.candidate_events "
        "WHERE contact_id = $1 AND event_type = 'lab_message'",
        contact_id,
    )
    assert count == 0


async def test_a_video_reaches_the_brain_through_the_real_stack(  # type: ignore[no-untyped-def]
    e2e_bot,
    seeded_trainee,
    test_pool: asyncpg.Pool,
) -> None:
    """vision-speed T8: with the dialog open, a manager's video passes the
    GLOBAL ContentFilterMiddleware (the in_dialog rule gained "video"),
    downloads through the mock server, captures, starts the capture-time
    prefetch and reaches the brain as `[файл получен: video]`. Handler tests
    call `on_dialog_input` directly — only this path proves the
    dispatcher-level middleware lets the update through."""
    del seeded_trainee
    await run_migrations(test_pool)
    await _seed_lab(test_pool)
    contact_id, _passport_id = await _seed_girl(test_pool)

    container = e2e_bot.dispatcher["dishka_container"]
    pm = await container.get(NormalizerProcessManager)
    prompts: list[str] = []

    async def _send(chat_id: int, prompt: str, **kw: Any) -> AsyncIterator[StreamEvent]:
        prompts.append(prompt)
        await asyncio.sleep(0)
        yield StreamEvent(kind="end", text="Вижу видео.")

    pm.send = _send
    pm.is_alive = lambda _tid: True

    await e2e_bot.send_message("/start")
    await e2e_bot.click_button(TabSwitch(to="potential").pack())
    await e2e_bot.click_button(PotListOpen(contact_id=contact_id).pack())
    await e2e_bot.click_button(
        AnalysesMenuSub(action=AnalysesMenuAction.ANALYSES).pack()
    )
    await e2e_bot.send_video(file_id="vid-e2e-1")

    assert any("[файл получен: video]" in p for p in prompts), prompts
    capture = await container.get(FileCaptureService)
    assert capture.capture.await_args is not None
    assert capture.capture.await_args.kwargs["file_id"] == "vid-e2e-1"
    prefetcher = await container.get(VisionPrefetchService)
    prefetcher.start.assert_called_once()
    assert prefetcher.start.call_args.kwargs["file_id"] == "vid-e2e-1"
    assert prefetcher.start.call_args.kwargs["mime"].startswith("video/")


async def test_two_faces_arrive_as_one_album_with_a_trailing_keyboard(  # type: ignore[no-untyped-def]
    e2e_bot,
    seeded_trainee,
    test_pool: asyncpg.Pool,
) -> None:
    """vision-speed T10 / C37 principle 3: a reply naming TWO whitelisted
    identity photos posts ONE sendMediaGroup — caption on the LAST item, no
    reply_markup on the album — plus a trailing carrier message wearing the
    keyboard (albums cannot carry one)."""
    del seeded_trainee
    await run_migrations(test_pool)
    await _seed_lab(test_pool)
    contact_id, _passport_id = await _seed_girl(test_pool)

    container = e2e_bot.dispatcher["dishka_container"]
    pm = await container.get(NormalizerProcessManager)

    async def _send(chat_id: int, prompt: str, **kw: Any) -> AsyncIterator[StreamEvent]:
        await asyncio.sleep(0)
        # The real search_identity signals its photo ids and the whitelist
        # grows from the SAME turn (C13) — mimic the tool's side effect, then
        # name both girls on one line.
        kw["tool_context"].signals.photo_file_ids.extend(["pA-e2e", "pB-e2e"])
        yield StreamEvent(
            kind="end", text="Смотрите, две девочки.\n[[PHOTO: pA-e2e, pB-e2e]]"
        )

    pm.send = _send
    pm.is_alive = lambda _tid: True

    await _enter_dialog_and_type(e2e_bot, contact_id)

    albums = e2e_bot._server.tracker.get_send_media_group_requests()
    assert len(albums) == 1, [a.data for a in albums]
    media = albums[0].data["media"]
    if isinstance(media, str):
        media = json.loads(media)
    assert [m["media"] for m in media] == ["pA-e2e", "pB-e2e"]
    assert not media[0].get("caption")
    assert "две девочки" in media[1]["caption"]
    assert not albums[0].data.get("reply_markup")
    # the keyboard rides its own trailing carrier message
    last_bot = e2e_bot.get_bot_messages()[-1]
    assert last_bot.reply_markup is not None
