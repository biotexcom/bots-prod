"""ф5а T10: the lab Q&A composer on the conductor — the text handler is
enqueue-only, the batch runner composes the raw-line prompt, and the ✅ commit
(C-Exec-6) runs OFF-handler under the topic lock."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import structlog
from aiogram import Bot
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import AnyOf, Provider, Scope, make_async_container, provide
from fakeredis.aioredis import FakeRedis

from apps.lab.config import LabConfig
from apps.lab.features.dialog.handlers import create_lab_dialog_router
from apps.lab.features.dialog.runner import build_lab_batch_runner
from apps.lab.models.send import LabSend
from apps.lab.providers.confirm_deps import LabConfirmDeps
from apps.lab.providers.dialog import LabDialogProcessManager
from apps.lab.repositories.lab_partners_repo import LabPartnersRepository
from apps.lab.repositories.lab_repo import LabRepository
from libs.flows.brain_dialog import BrainDialogSG
from libs.flows.delivered_refs import DeliveredKind, DeliveredRef, DeliveredRefsRepo
from libs.flows.observer_proposals import (
    ObserverProposalKind,
    ObserverProposalsRepo,
    ProposalConfidence,
    ProposalFate,
    ProposalPressSide,
    ProposalRaiseSide,
    ProposalRow,
    ProposalStateReader,
    ProposalSweepSide,
)
from libs.flows.topic_turns import (
    BatchInfo,
    TopicKey,
    TopicLine,
    TopicTurnConductor,
    TopicTurnQueue,
    TurnOutcome,
)
from libs.lab_link import CandidateLabSink
from libs.telegram.group_sender import GroupSender
from libs.templates.flows import FlowPrompts
from libs.templates.observer import ObserverTemplates
from libs.topics.topic_service import GENERAL_THREAD_ID
from tests.apps.lab.services.conftest import _instant
from tests.mock_server.helpers import topic_storage_key

LAB_ID = 7
GROUP_ID = -1001234567890
THREAD = 42
_KEY = TopicKey(chat_id=GROUP_ID, thread_id=THREAD)


def _registry() -> dict[int, LabConfig]:
    return {LAB_ID: LabConfig(lab_id=LAB_ID, name="Zilola", group_id=GROUP_ID)}


def _proposals_stub() -> AsyncMock:
    obs = AsyncMock(spec=ObserverProposalsRepo)
    obs.pending_of_kind.return_value = None
    obs.insert_raise.return_value = 1
    obs.get.return_value = None
    obs.latest_pending.return_value = None
    obs.pending_by_msg_id.return_value = None
    obs.pending_for_topic.return_value = []
    obs.open_relays.return_value = []
    obs.recent_confirmed_relays.return_value = []
    return obs


class _Mocks:
    def __init__(self) -> None:
        self.repo = AsyncMock(spec=LabRepository)
        self.manager = AsyncMock(spec=LabDialogProcessManager)
        self.sink = AsyncMock()
        self.bot = AsyncMock()
        self.sender = GroupSender(self.bot, sleeper=_instant)
        self.conductor: TopicTurnConductor = AsyncMock(spec=TopicTurnConductor)
        self.proposals = _proposals_stub()
        self.delivered = AsyncMock(spec=DeliveredRefsRepo)
        self.delivered.get_many.return_value = {}
        self.lab_partners = AsyncMock(spec=LabPartnersRepository)
        self.lab_partners.is_operator.return_value = True


class _Deps(Provider):
    def __init__(self, m: _Mocks) -> None:
        super().__init__()
        self._m = m

    @provide(scope=Scope.APP)
    def registry(self) -> dict[int, LabConfig]:
        return _registry()

    @provide(scope=Scope.REQUEST)
    def repo(self) -> LabRepository:
        return self._m.repo

    @provide(scope=Scope.APP)
    def manager(self) -> LabDialogProcessManager:
        return self._m.manager

    @provide(scope=Scope.APP)
    def sink(self) -> CandidateLabSink:
        return self._m.sink

    @provide(scope=Scope.APP)
    def conductor(self) -> TopicTurnConductor:
        return self._m.conductor

    @provide(scope=Scope.APP)
    async def sender(self) -> AsyncIterator[GroupSender]:
        yield self._m.sender
        await self._m.sender.stop()

    @provide(scope=Scope.REQUEST)
    def proposals(
        self,
    ) -> AnyOf[
        ObserverProposalsRepo,
        ProposalRaiseSide,
        ProposalPressSide,
        ProposalStateReader,
        ProposalSweepSide,
    ]:
        return self._m.proposals

    @provide(scope=Scope.REQUEST)
    def delivered(self) -> DeliveredRefsRepo:
        return self._m.delivered

    @provide(scope=Scope.REQUEST)
    def lab_partners(self) -> LabPartnersRepository:
        return self._m.lab_partners

    @provide(scope=Scope.REQUEST)
    def confirm_deps(self) -> LabConfirmDeps:
        return LabConfirmDeps(
            registry=_registry(),
            sink=self._m.sink,
            manager=self._m.manager,
            conductor=self._m.conductor,
            sender=self._m.sender,
        )


@pytest.fixture
def mocks() -> _Mocks:
    return _Mocks()


def _msg(
    *,
    text: str = "Ertaga keladi",
    thread_id: int | None = THREAD,
    reply_to: int | None = None,
) -> MagicMock:
    msg = MagicMock()
    msg.from_user.id = 9001
    msg.message_id = 600
    msg.bot = AsyncMock()
    msg.bot.id = 42
    msg.bot.me.return_value = MagicMock(username="lab_bot", first_name="Lab")
    msg.chat.id = GROUP_ID
    msg.message_thread_id = thread_id
    msg.text = text
    msg.reply_to_message = (
        MagicMock(message_id=reply_to, text="вопрос") if reply_to is not None else None
    )
    return msg


def _handler(router_event: Any, name: str) -> Any:
    for h in router_event.handlers:
        if h.callback.__name__ == name:
            return h.callback
    raise AssertionError(f"handler {name} not found")


def _state(storage: BaseStorage, thread: int | None = THREAD) -> FSMContext:
    return FSMContext(storage=storage, key=topic_storage_key(GROUP_ID, thread, 1))


async def _run_text(mocks: _Mocks, msg: MagicMock, thread: int | None = THREAD) -> Any:
    container = make_async_container(_Deps(mocks))
    router = create_lab_dialog_router()
    handler = _handler(router.message, "on_lab_dialog_text")
    try:
        async with container() as req:
            await handler(
                msg, state=_state(MemoryStorage(), thread), dishka_container=req
            )
    finally:
        await container.close()
    return mocks.conductor


# -- enqueue handler ------------------------------------------------------


async def test_girl_topic_text_is_enqueued(
    mocks: _Mocks, make_lab_send: Callable[..., LabSend]
) -> None:
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        topic_thread_id=THREAD,
        contact_id=101,
    )
    conductor = await _run_text(mocks, _msg())
    conductor.submit.assert_awaited_once()
    key, line = conductor.submit.await_args.args
    assert key == _KEY
    assert isinstance(line, TopicLine)
    assert line.surface == "lab_operator"
    assert line.from_id == 9001


async def test_general_topic_text_is_enqueued_without_a_send_lookup(
    mocks: _Mocks,
) -> None:
    conductor = await _run_text(
        mocks, _msg(thread_id=GENERAL_THREAD_ID), thread=GENERAL_THREAD_ID
    )
    conductor.submit.assert_awaited_once()
    mocks.repo.by_thread.assert_not_awaited()


async def test_dead_girl_topic_is_ignored(mocks: _Mocks) -> None:
    mocks.repo.by_thread.return_value = None
    conductor = await _run_text(mocks, _msg())
    conductor.submit.assert_not_awaited()


async def test_mention_is_urgent(
    mocks: _Mocks, make_lab_send: Callable[..., LabSend]
) -> None:
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        topic_thread_id=THREAD,
        contact_id=101,
    )
    conductor = await _run_text(mocks, _msg(text="@lab_bot javob ber"))
    assert conductor.submit.await_args.kwargs["urgent"] is True


# -- batch runner ---------------------------------------------------------


class _Req:
    def __init__(self, mapping: dict[type, Any]) -> None:
        self._m = mapping
        self.parent_container = None

    async def get(self, t: type) -> Any:
        return self._m[t]


class _FakeContainer:
    def __init__(self, mapping: dict[type, Any]) -> None:
        self._m = mapping

    def __call__(self) -> _FakeContainer:
        return self

    async def __aenter__(self) -> _Req:
        return _Req(self._m)

    async def __aexit__(self, *_a: object) -> bool:
        return False


def _runner_container(mocks: _Mocks, storage: BaseStorage) -> _FakeContainer:
    bot = MagicMock(spec=Bot)
    bot.id = 1  # matches topic_storage_key's default bot_id so state reads align
    return _FakeContainer(
        {
            dict[int, LabConfig]: _registry(),
            LabRepository: mocks.repo,
            LabDialogProcessManager: mocks.manager,
            Bot: bot,
            BaseStorage: storage,
            TopicTurnQueue: TopicTurnQueue(FakeRedis(decode_responses=True)),
            ObserverProposalsRepo: mocks.proposals,
            ProposalRaiseSide: mocks.proposals,
            ProposalPressSide: mocks.proposals,
            ProposalStateReader: mocks.proposals,
            ProposalSweepSide: mocks.proposals,
            DeliveredRefsRepo: mocks.delivered,
            GroupSender: mocks.sender,
        }
    )


def _line(
    mid: int, text: str, *, reply: str | None = None, reply_id: int | None = None
) -> TopicLine:
    return TopicLine(
        message_id=mid,
        from_id=9001,
        text=text,
        surface="lab_operator",
        ts="2026-07-14T10:32:00+05:00",
        reply_to_message_id=reply_id,
        reply_quote=reply,
    )


async def _run_batch(
    mocks: _Mocks, storage: BaseStorage, lines: tuple[TopicLine, ...], rebuild: int = 0
) -> AsyncMock:
    runner = build_lab_batch_runner(_runner_container(mocks, storage))  # type: ignore[arg-type]
    with patch(
        "apps.lab.features.dialog.runner.run_topic_turn",
        AsyncMock(return_value=TurnOutcome.POSTED),
    ) as rtt:
        await runner(_KEY, lines, BatchInfo(waited_s=0.0, rebuild_streak=rebuild))
    return rtt


async def test_first_batch_composes_role_place_and_raw_input(
    mocks: _Mocks, make_lab_send: Callable[..., LabSend]
) -> None:
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        topic_thread_id=THREAD,
        contact_id=101,
    )
    rtt = await _run_batch(
        mocks,
        MemoryStorage(),
        (_line(600, "Ertaga keladi"), _line(601, "yana", reply="вопрос")),
    )
    assert rtt.await_args is not None
    prompt = rtt.await_args.kwargs["prompt"]
    assert prompt.startswith("ROLE: lab-dialog")
    assert "PLACE:" in prompt
    # F2-12: RAW text, no speaker attribution, but every line is [#id]-tagged.
    assert "INPUT:\n[#600] Ertaga keladi" in prompt
    assert "[#601] yana (reply to: «вопрос»)" in prompt
    deps = rtt.await_args.args[0]
    assert deps.dialog_key == 5  # C4: girl topic → send_id
    assert deps.output_language == "uz"


async def test_compose_prompt_tags_every_line_with_message_id(
    mocks: _Mocks, make_lab_send: Callable[..., LabSend]
) -> None:
    # F2-12/F2-52: the reply-marker vocabulary — the brain can only cite ids
    # its INPUT exposes, so every lab line now carries [#id].
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=THREAD
    )
    rtt = await _run_batch(
        mocks,
        MemoryStorage(),
        (_line(31, "Qon tahlili tayyor"), _line(32, "Ertaga keladi")),
    )
    assert rtt.await_args is not None
    prompt = rtt.await_args.kwargs["prompt"]
    assert "[#31] Qon tahlili tayyor" in prompt
    assert "[#32] Ertaga keladi" in prompt


async def test_lab_reply_targets_accumulate_across_batches(
    mocks: _Mocks, make_lab_send: Callable[..., LabSend]
) -> None:
    # F2-12: the lab's known-id set is `seen_message_ids` — the CURRENT batch
    # plus every past one (the doctor's speaker_map precedent).
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=THREAD
    )
    storage = MemoryStorage()
    await _run_batch(mocks, storage, (_line(31, "birinchi"),))
    rtt = await _run_batch(mocks, storage, (_line(32, "ikkinchi"),))
    assert rtt.await_args is not None
    seam = rtt.await_args.args[0].observer_seam
    assert seam is not None
    assert {31, 32} <= seam.reply_targets


async def test_reply_onto_delivered_file_resolves_in_girl_topic(
    mocks: _Mocks, make_lab_send: Callable[..., LabSend]
) -> None:
    # f8b row 17: a reply onto a bot-delivered FILE resolves to a file
    # reference on the lab girl topic; the raw quote is replaced.
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        topic_thread_id=THREAD,
        contact_id=101,
    )
    mocks.delivered.get_many.return_value = {
        555: DeliveredRef(
            chat_id=GROUP_ID,
            message_id=555,
            thread_id=THREAD,
            kind=DeliveredKind.FILE,
            ref={"file_no": 2, "label": "analysis_form"},
        ),
    }
    rtt = await _run_batch(
        mocks,
        MemoryStorage(),
        (_line(601, "mana", reply="старое", reply_id=555),),
    )
    assert rtt.await_args is not None
    assert rtt.await_args is not None
    prompt = rtt.await_args.kwargs["prompt"]
    assert "(reply to: file 2 — analysis_form)" in prompt
    assert "старое" not in prompt
    mocks.delivered.get_many.assert_awaited_once_with(GROUP_ID, [555])


async def test_first_batch_captures_the_expected_line(
    mocks: _Mocks, make_lab_send: Callable[..., LabSend]
) -> None:
    # ф6 T14: a fresh send (all panel slots empty) → the ОЖИДАЕТСЯ line rides
    # the first-turn prompt AND lands in brain_dialogs.context.expected.
    from apps.lab.models.enums import LabProgram
    from apps.lab.models.snapshot import build_initial_snapshot

    snap = build_initial_snapshot(LabProgram.SURROGATE, "Каримова").model_dump(
        mode="json"
    )
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        topic_thread_id=THREAD,
        contact_id=101,
        snapshot=snap,
    )
    rtt = await _run_batch(mocks, MemoryStorage(), (_line(600, "Ertaga keladi"),))
    assert rtt.await_args is not None
    prompt = rtt.await_args.kwargs["prompt"]
    assert "ОЖИДАЕТСЯ: пусто ещё" in prompt  # rides the first-turn prompt
    deps = rtt.await_args.args[0]
    assert deps.capture_meta.context["expected"].startswith("ОЖИДАЕТСЯ: пусто ещё")


async def test_general_batch_keys_negative_lab_id(mocks: _Mocks) -> None:
    storage = MemoryStorage()
    container = _runner_container(mocks, storage)
    runner = build_lab_batch_runner(container)  # type: ignore[arg-type]
    with patch(
        "apps.lab.features.dialog.runner.run_topic_turn",
        AsyncMock(return_value=TurnOutcome.POSTED),
    ) as rtt:
        await runner(
            TopicKey(chat_id=GROUP_ID, thread_id=None),
            (_line(600, "Umumiy savol"),),
            BatchInfo(waited_s=0.0, rebuild_streak=0),
        )
    assert rtt.await_args is not None
    assert rtt.await_args.args[0].dialog_key == -LAB_ID
    mocks.repo.by_thread.assert_not_awaited()


async def test_general_batch_builds_observer_seam(mocks: _Mocks) -> None:
    # f8c row 29: the General thread is a full observer room (minus girl-bound
    # tools) — its turns now carry an observer seam (was None) and the observer
    # STATE head runs (proposal reader queried at thread None).
    storage = MemoryStorage()
    runner = build_lab_batch_runner(_runner_container(mocks, storage))  # type: ignore[arg-type]
    with patch(
        "apps.lab.features.dialog.runner.run_topic_turn",
        AsyncMock(return_value=TurnOutcome.POSTED),
    ) as rtt:
        await runner(
            TopicKey(chat_id=GROUP_ID, thread_id=None),
            (_line(600, "Umumiy savol"),),
            BatchInfo(waited_s=0.0, rebuild_streak=0),
        )
    assert rtt.await_args is not None
    deps = rtt.await_args.args[0]
    assert deps.observer_seam is not None
    mocks.proposals.pending_for_topic.assert_awaited_with(GROUP_ID, None)


async def test_general_reply_onto_delivered_file_resolves(mocks: _Mocks) -> None:
    # f8c row 29: General now has a deliveries map — a reply onto a bot-delivered
    # FILE resolves to a file reference (was raw-quote-only before).
    mocks.delivered.get_many.return_value = {
        555: DeliveredRef(
            chat_id=GROUP_ID,
            message_id=555,
            thread_id=None,
            kind=DeliveredKind.FILE,
            ref={"file_no": 2, "label": "analysis_form"},
        ),
    }
    storage = MemoryStorage()
    runner = build_lab_batch_runner(_runner_container(mocks, storage))  # type: ignore[arg-type]
    with patch(
        "apps.lab.features.dialog.runner.run_topic_turn",
        AsyncMock(return_value=TurnOutcome.POSTED),
    ) as rtt:
        await runner(
            TopicKey(chat_id=GROUP_ID, thread_id=None),
            (_line(601, "mana", reply="старое", reply_id=555),),
            BatchInfo(waited_s=0.0, rebuild_streak=0),
        )
    assert rtt.await_args is not None
    prompt = rtt.await_args.kwargs["prompt"]
    assert "(reply to: file 2 — analysis_form)" in prompt
    mocks.delivered.get_many.assert_awaited_once_with(GROUP_ID, [555])


async def test_rebuild_prepends_and_reply_target_is_the_last_reply_line(
    mocks: _Mocks, make_lab_send: Callable[..., LabSend]
) -> None:
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        topic_thread_id=THREAD,
        contact_id=101,
    )
    storage = MemoryStorage()
    rtt = await _run_batch(
        mocks,
        storage,
        (_line(600, "a", reply_id=111), _line(601, "b", reply_id=222)),
        rebuild=1,
    )
    assert rtt.await_args is not None
    assert rtt.await_args.kwargs["prompt"].startswith("REBUILD:")
    data = await _state(storage).get_data()
    assert data["reply_target"] == 222  # the LAST reply-carrying line


async def test_lab_runner_tracks_only_bot_messages_for_cleanup(
    mocks: _Mocks, make_lab_send: Callable[..., LabSend]
) -> None:
    # f8a T6 (clarify #5, design §4.3): the lab runner never tracks a human line
    # id for cleanup — only bot messages are deleted on ✅/◀.
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        topic_thread_id=THREAD,
        contact_id=101,
    )
    storage = MemoryStorage()
    await _run_batch(mocks, storage, (_line(600, "a"),))
    data = await _state(storage).get_data()
    assert 600 not in data.get("dialog_msg_ids", [])


async def test_gone_send_drops_batch(mocks: _Mocks) -> None:
    mocks.repo.by_thread.return_value = None
    runner = build_lab_batch_runner(_runner_container(mocks, MemoryStorage()))  # type: ignore[arg-type]
    with structlog.testing.capture_logs() as logs:
        outcome = await runner(
            _KEY, (_line(600, "x"),), BatchInfo(waited_s=0.0, rebuild_streak=0)
        )
    assert outcome is TurnOutcome.DROPPED
    assert any(e["event"] == "topic_batch_dropped_no_case" for e in logs)


# -- off-handler confirm --------------------------------------------------


def _cb() -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 9001
    cb.message.message_id = 610
    cb.message.chat.id = GROUP_ID
    cb.message.message_thread_id = THREAD
    cb.bot = AsyncMock()
    cb.answer = AsyncMock()
    return cb


async def _run_confirm(
    mocks: _Mocks,
    storage: BaseStorage,
    data: dict[str, Any],
    *,
    cb: MagicMock | None = None,
) -> CallbackAnswer:
    """Drive the ✅ handler and hand back the CallbackAnswer it was given, so a
    test can assert the middleware's deferred answer was disabled (fix-2 I4:
    one press = exactly one answerCallbackQuery)."""
    state = _state(storage)
    await state.set_state(BrainDialogSG.in_dialog)
    await state.set_data(data)
    container = make_async_container(_Deps(mocks))
    handler = _handler(create_lab_dialog_router().callback_query, "on_lab_confirm")
    cb = cb if cb is not None else _cb()
    cb.bot = mocks.bot  # the confirm-delete rides cb.bot — make it inspectable
    answer = CallbackAnswer(answered=False)
    try:
        async with container() as req:
            await handler(
                cb, state=state, callback_answer=answer, dishka_container=req
            )
            await asyncio.sleep(0.05)  # the commit runs off-handler
    finally:
        await container.close()
    return answer


async def test_confirm_commits_sink_first_no_final_post(mocks: _Mocks) -> None:
    # f8a §4.3 (clarify #6): ✅ writes the sink FIRST (lights the manager's
    # badge) and reposts NO final message (the operator's own words remain).
    # F2-53 §8: the pressed keyboard is STRIPPED, no group message is deleted.
    mocks.conductor = _real_conductor()
    cb = _cb()
    cb.message.message_id = 610
    await _run_confirm(
        mocks,
        MemoryStorage(),
        {
            "send_id": 5,
            "contact_id": 101,
            "reply_target": 333,
            "confirm_body": "Javob tayyor",
            "confirm_facts": '{"text_ru": "Ответ готов"}',
            "dialog_msg_ids": [600, 601],
            "initiator_id": 9001,
        },
        cb=cb,
    )
    await _wait(lambda: mocks.sink.lab_message.await_count > 0)
    mocks.sink.lab_message.assert_awaited_once_with(
        contact_id=101,
        send_id=5,
        text_uz="Javob tayyor",
        text_ru="Ответ готов",
        file_ids=[],
        reply_to_message_id=333,
        created_by=9001,
    )
    # the pressed keyboard is stripped (via the real GroupSender → bot); nothing
    # is deleted.
    await _wait(lambda: mocks.bot.edit_message_reply_markup.await_count > 0)
    mocks.bot.delete_messages.assert_not_awaited()
    await mocks.conductor.shutdown()


async def test_lab_sink_failure_pages_and_closes_the_dialog(mocks: _Mocks) -> None:
    # Owner revision 2026-07-18: the screen left at the press — a sink failure
    # pages the error topic (exception log) and CLOSES the dialog; the pending
    # row stays in the DB for the manual owner operation. No stash, no alert.
    mocks.conductor = _real_conductor()
    mocks.sink.lab_message.side_effect = RuntimeError("db down")
    storage = MemoryStorage()
    with structlog.testing.capture_logs() as logs:
        await _run_confirm(
            mocks,
            storage,
            {
                "send_id": 5,
                "contact_id": 101,
                "confirm_body": "Javob",
                "confirm_facts": '{"text_ru": "Ответ"}',
                "dialog_msg_ids": [600],
                "initiator_id": 9001,
                "pending_proposal_id": 3,
            },
        )
        await _wait(lambda: mocks.sink.lab_message.await_count > 0)
        await asyncio.sleep(0.05)  # settle the failure-cleanup path
    assert any(e["event"] == "lab_dialog_sink_failed" for e in logs)
    mocks.proposals.set_fate.assert_not_awaited()
    mocks.bot.send_message.assert_not_awaited()
    assert await _state(storage).get_state() is None  # cleanup closed the dialog
    await mocks.conductor.shutdown()


async def test_second_press_after_commit_cleared_state_never_reposts(
    mocks: _Mocks,
) -> None:
    # Post-work CR: the first press's commit clears the FSM state at its end;
    # a second press queued behind it must drop inside the locked body — the
    # guard reads the state UNDER the lock, so the duplicate never posts.
    mocks.conductor = _real_conductor()
    storage = MemoryStorage()
    state = _state(storage)
    await state.set_data(
        {
            "send_id": 5,
            "contact_id": 101,
            "confirm_body": "Javob",
            "confirm_facts": '{"text_ru": "Ответ"}',
            "dialog_msg_ids": [600],
            "initiator_id": 9001,
        }
    )
    await state.set_state(None)  # the first commit already ended the dialog
    container = make_async_container(_Deps(mocks))
    handler = _handler(create_lab_dialog_router().callback_query, "on_lab_confirm")
    try:
        async with container() as req:
            with structlog.testing.capture_logs() as logs:
                await handler(
                    _cb(),
                    state=state,
                    callback_answer=CallbackAnswer(answered=False),
                    dishka_container=req,
                )
                await asyncio.sleep(0.05)
    finally:
        await container.close()
    mocks.sink.lab_message.assert_not_awaited()  # never re-posted
    mocks.bot.send_message.assert_not_awaited()
    assert any(e["event"] == "lab_confirm_already_committed" for e in logs)
    await mocks.conductor.shutdown()


def _real_conductor() -> TopicTurnConductor:
    return TopicTurnConductor(TopicTurnQueue(FakeRedis(decode_responses=True)))


async def _wait(cond: Callable[[], bool], timeout: float = 2.0) -> None:
    async def _poll() -> None:
        while not cond():
            await asyncio.sleep(0.01)

    await asyncio.wait_for(_poll(), timeout=timeout)


async def test_setup_attaches_group_guard() -> None:
    from apps.lab.features.dialog import setup

    container = AsyncMock()

    async def _get(t: Any) -> Any:
        if t is TopicTurnConductor:
            return AsyncMock(spec=TopicTurnConductor)
        return _registry()

    container.get = _get
    router = await setup(container)
    assert router.name == "lab_dialog"
    assert router.message.outer_middleware
    assert router.callback_query.outer_middleware


# -- f7 observer mirrors (Task 4) -------------------------------------------


async def test_lab_press_with_buffered_lines_still_commits(mocks: _Mocks) -> None:
    # Locked rule 5: no queue pre-checks — the press waits for the topic lock
    # and commits what is on screen; no synthetic re-queue exists any more.
    mocks.conductor = _real_conductor()
    key = TopicKey(chat_id=GROUP_ID, thread_id=THREAD)
    await mocks.conductor.queue.push(
        key,
        TopicLine(
            message_id=700,
            from_id=9001,
            text="yana savol",
            surface="lab_operator",
            ts="2026-07-14T10:40:00+05:00",
        ),
    )
    await _run_confirm(
        mocks,
        MemoryStorage(),
        {
            "send_id": 5,
            "contact_id": 101,
            "confirm_body": "Javob tayyor",
            "confirm_facts": '{"text_ru": "Ответ готов"}',
            "dialog_msg_ids": [600],
            "initiator_id": 9001,
        },
    )
    mocks.sink.lab_message.assert_awaited_once()
    queued = await mocks.conductor.queue.peek(key, 10)
    assert all("нажал" not in ln.text for ln in queued)  # nothing re-queued


def test_lab_edit_and_cancel_handlers_are_gone() -> None:
    # F2-53 §5: the ✏️/◀ proposal-card world retires in groups — only CONFIRM
    # survives on the lab router; nothing deletes a group message.
    from pathlib import Path

    src = Path("apps/lab/features/dialog/handlers.py").read_text(encoding="utf-8")
    assert "FlowStepAction.EDIT" not in src
    assert "FlowStepAction.CANCEL" not in src
    assert "delete_messages" not in src


async def test_lab_confirm_refused_for_non_operator(mocks: _Mocks) -> None:
    # f8a §4.1: the three lab buttons are operator-only — a non-operator ✅ gets
    # the no-access toast and commits nothing.
    mocks.lab_partners.is_operator.return_value = False
    with structlog.testing.capture_logs() as logs:
        await _run_confirm(
            mocks,
            MemoryStorage(),
            {
                "send_id": 5,
                "contact_id": 101,
                "confirm_body": "Javob",
                "confirm_facts": '{"text_ru": "Ответ"}',
                "dialog_msg_ids": [600],
                "initiator_id": 9001,
            },
        )
    mocks.sink.lab_message.assert_not_awaited()  # nothing committed
    assert any(e["event"] == "lab_press_refused_not_operator" for e in logs)


async def test_lab_confirm_on_general_thread_logs_and_drops(mocks: _Mocks) -> None:
    # F-2A-1: a confirm keyboard in the General thread (thread_id=None) must not
    # crash — the assert is gone; it logs and drops.
    state = _state(MemoryStorage(), thread=None)
    await state.set_state(BrainDialogSG.in_dialog)
    await state.set_data({"send_id": 5, "confirm_body": "Javob", "initiator_id": 9001})
    container = make_async_container(_Deps(mocks))
    handler = _handler(create_lab_dialog_router().callback_query, "on_lab_confirm")
    cb = _cb()
    cb.message.message_thread_id = None
    with structlog.testing.capture_logs() as logs:
        try:
            async with container() as req:
                await handler(
                cb,
                state=state,
                callback_answer=CallbackAnswer(answered=False),
                dishka_container=req,
            )
                await asyncio.sleep(0.05)
        finally:
            await container.close()
    mocks.sink.lab_message.assert_not_awaited()
    assert any(e["event"] == "lab_confirm_general_ignored" for e in logs)


async def test_lab_empty_body_press_still_toasts(mocks: _Mocks) -> None:
    # fix-2 ledger 7: the empty-body guard keeps its early return, but the press
    # is ANSWERED — a press that reaches a human always says something.
    state = _state(MemoryStorage())
    await state.set_state(BrainDialogSG.in_dialog)
    await state.set_data({"send_id": 5, "confirm_body": "", "initiator_id": 9001})
    cb = _cb()
    container = make_async_container(_Deps(mocks))
    handler = _handler(create_lab_dialog_router().callback_query, "on_lab_confirm")
    try:
        async with container() as req:
            await handler(
                cb,
                state=state,
                callback_answer=CallbackAnswer(answered=False),
                dishka_container=req,
            )
    finally:
        await container.close()
    cb.answer.assert_awaited_once_with(text=FlowPrompts.brain_doing())
    mocks.sink.lab_message.assert_not_awaited()


# -- f7 Task 12: the lab under the same comb --------------------------------


def _prow(pid: int, **over: Any) -> ProposalRow:
    base: dict[str, Any] = {
        "id": pid,
        "contact_id": 101,
        "surface": "lab",
        "chat_id": GROUP_ID,
        "thread_id": THREAD,
        "kind": ObserverProposalKind.VERDICT,
        "confidence": ProposalConfidence.CONFIDENT,
        "summary": f"summary {pid}",
        "payload": {"body": "Javob tayyor"},
        "trigger_span": {},
        "brain_version": "abc1234",
        "model": "sonnet-5",
        "proposal_msg_id": 610,
        "fate": None,
        "fate_at": None,
        "fate_actor_id": None,
        "fate_actor_role": None,
        "edit_diff": None,
        "superseded_by": None,
        "wrong_role_presses": 0,
        "effect_event_id": None,
        "relay": None,
        "created_at": None,
    }
    base.update(over)
    return ProposalRow(**base)


async def test_lab_both_topics_wire_the_observer_seam(
    mocks: _Mocks, make_lab_send: Callable[..., LabSend]
) -> None:
    # f8c row 29: BOTH the girl topic AND the girl-less General thread wire the
    # observer seam (fate hook + strip). General used to stay bare (C26 retired).
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        topic_thread_id=THREAD,
        contact_id=101,
    )
    rtt = await _run_batch(mocks, MemoryStorage(), (_line(600, "Ertaga keladi"),))
    assert rtt.await_args is not None
    assert rtt.await_args.args[0].observer_seam is not None  # girl topic
    # the General thread now also wires it
    runner = build_lab_batch_runner(_runner_container(mocks, MemoryStorage()))  # type: ignore[arg-type]
    with patch(
        "apps.lab.features.dialog.runner.run_topic_turn",
        AsyncMock(return_value=TurnOutcome.POSTED),
    ) as rtt_gen:
        await runner(
            TopicKey(chat_id=GROUP_ID, thread_id=None),
            (_line(601, "Umumiy savol"),),
            BatchInfo(waited_s=0.0, rebuild_streak=0),
        )
    assert rtt_gen.await_args is not None
    assert rtt_gen.await_args.args[0].observer_seam is not None


async def test_lab_state_lines_ride_first_turn_prompt(
    mocks: _Mocks, make_lab_send: Callable[..., LabSend]
) -> None:
    # Clarify 15: the observer STATE lines land in the PLACE head on the first
    # turn only, fetched for THIS topic (chat_id, thread_id).
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        topic_thread_id=THREAD,
        contact_id=101,
    )
    mocks.proposals.pending_for_topic.return_value = [_prow(3)]
    rtt = await _run_batch(mocks, MemoryStorage(), (_line(600, "Ertaga keladi"),))
    assert rtt.await_args is not None
    prompt = rtt.await_args.kwargs["prompt"]
    assert "pending proposal: " in prompt
    assert "[p3]" in prompt
    # F2-53 §4: pending_for_topic is now also read by the lift/restore pair, so
    # the STATE-head fetch is one of several — assert it happened for THIS topic.
    mocks.proposals.pending_for_topic.assert_any_await(GROUP_ID, THREAD)


async def test_lab_confirm_strips_keyboard_and_writes_fate(
    mocks: _Mocks,
) -> None:
    # F2-53 §8: ✅ STRIPS the pressed confirm's keyboard (never deletes a group
    # message), then the locked body sinks and writes the row's CONFIRMED fate.
    mocks.conductor = _real_conductor()
    mocks.proposals.get.return_value = _prow(3)
    mocks.proposals.pending_by_msg_id.return_value = _prow(3)  # pressed msg is it
    mocks.proposals.chain_first_payload.return_value = {"body": "Javob tayyor"}
    cb = _cb()
    cb.message.message_id = 610
    await _run_confirm(
        mocks,
        MemoryStorage(),
        {
            "send_id": 5,
            "contact_id": 101,
            "confirm_body": "Javob tayyor",
            "confirm_facts": '{"text_ru": "Ответ готов"}',
            "dialog_msg_ids": [600, 601],
            "initiator_id": 9001,
            "pending_proposal_id": 3,
        },
        cb=cb,
    )
    # F2-53 §8: the pressed keyboard is stripped (via the real GroupSender →
    # bot.edit_message_reply_markup); nothing is deleted.
    await _wait(lambda: mocks.bot.edit_message_reply_markup.await_count > 0)
    strip = mocks.bot.edit_message_reply_markup.await_args
    assert strip.kwargs["message_id"] == 610 and strip.kwargs["reply_markup"] is None
    mocks.bot.delete_messages.assert_not_awaited()
    await _wait(lambda: mocks.proposals.set_fate.await_count > 0)
    fate_call = mocks.proposals.set_fate.await_args
    assert fate_call.args[0] == 3
    assert fate_call.args[1] is ProposalFate.CONFIRMED
    assert fate_call.kwargs["actor_id"] == 9001
    mocks.bot.send_message.assert_not_awaited()  # no reposted final body
    await mocks.conductor.shutdown()


async def test_lab_outdated_press_strips_and_toasts(mocks: _Mocks) -> None:
    # Coverage gap proven by the post-work test-analyzer (branch was dead in
    # tests): the pressed message resolves to NO pending row while a DIFFERENT
    # proposal is pending → strip the pressed keyboard + the outdated toast +
    # observer_outdated_press; the commit body never runs.
    mocks.conductor = _real_conductor()
    mocks.proposals.pending_by_msg_id.return_value = None  # pressed msg is stale
    mocks.proposals.get.return_value = _prow(9)  # the FSM-stashed newer row
    mocks.proposals.latest_pending.return_value = _prow(9)
    storage = MemoryStorage()
    cb = _cb()
    with structlog.testing.capture_logs() as logs:
        await _run_confirm(
            mocks,
            storage,
            {
                "send_id": 5,
                "contact_id": 101,
                "confirm_body": "Javob",
                "confirm_facts": '{"text_ru": "Ответ"}',
                "dialog_msg_ids": [600],
                "initiator_id": 9001,
                "pending_proposal_id": 9,
            },
            cb=cb,
        )
    assert any(e["event"] == "observer_outdated_press" for e in logs)
    # the outdated gate refused BEFORE any commit machinery ran
    mocks.sink.lab_message.assert_not_awaited()
    mocks.proposals.set_fate.assert_not_awaited()
    strip = mocks.bot.edit_message_reply_markup.await_args
    assert strip is not None
    assert strip.kwargs["message_id"] == 610
    assert strip.kwargs["reply_markup"] is None
    cb.answer.assert_awaited_once_with(text=ObserverTemplates.outdated_toast())
    await mocks.conductor.shutdown()


async def test_girl_topic_reply_reference_rides_the_line(
    mocks: _Mocks, make_lab_send: Callable[..., LabSend]
) -> None:
    # f8b post-work (coverage): the handler threads reply_to_message_id + quote
    # onto the enqueued TopicLine — the resolution rule downstream was
    # property-tested, this seam was not.
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        topic_thread_id=THREAD,
        contact_id=101,
    )
    conductor = await _run_text(mocks, _msg(reply_to=444))
    _key, line = conductor.submit.await_args.args
    assert line.reply_to_message_id == 444
    assert line.reply_quote == "вопрос"


def _relay_row(pid: int) -> ProposalRow:
    return _prow(
        pid,
        thread_id=None,
        kind=ObserverProposalKind.RELAY_OUT,
        payload={
            "recipient": "manager",
            "text": "javob",
            "text_ru": "ответ",
            "press_class": "qa",
            "file_ids": [],
            "file_kinds": [],
        },
    )


async def test_lab_general_relay_confirm_delivers_via_dm(mocks: _Mocks) -> None:
    # Coverage review #2 (mutation-probed: the General branch of on_lab_confirm
    # was dead in tests): a ✅ press in the General thread on a resolvable
    # RELAY_OUT row must reach delivery — the asking manager's DM — and write
    # the relay bookkeeping.
    mocks.conductor = _real_conductor()
    row = _relay_row(6)
    mocks.proposals.pending_by_msg_id.return_value = row
    mocks.proposals.get.return_value = row
    mocks.proposals.chain_first_payload.return_value = {"body": "javob"}
    mocks.delivered.recent_manager_senders.return_value = [4001]
    cb = _cb()
    cb.message.message_id = 610
    cb.message.message_thread_id = None
    state = _state(MemoryStorage(), thread=None)
    await state.set_state(BrainDialogSG.in_dialog)
    await state.set_data(
        {"dialog_msg_ids": [600], "initiator_id": 9001, "pending_proposal_id": 6}
    )
    container = make_async_container(_Deps(mocks))
    handler = _handler(create_lab_dialog_router().callback_query, "on_lab_confirm")
    cb.bot = mocks.bot
    try:
        async with container() as req:
            await handler(
                cb,
                state=state,
                callback_answer=CallbackAnswer(answered=False),
                dishka_container=req,
            )
            await _wait(lambda: mocks.proposals.record_relay_sent.await_count > 0)
    finally:
        await mocks.conductor.shutdown()
        await container.close()
    dm = mocks.bot.send_message.await_args
    assert dm.kwargs["chat_id"] == 4001  # the asking manager's DM chat
    assert "ответ" in dm.kwargs["text"]
    relay = mocks.proposals.record_relay_sent.await_args.args[1]
    assert relay["recipient"] == "manager"
    # F2-53 §8: the pressed keyboard is stripped, no group message is deleted.
    strip = mocks.bot.edit_message_reply_markup.await_args
    assert strip.kwargs["message_id"] == 610 and strip.kwargs["reply_markup"] is None
    mocks.bot.delete_messages.assert_not_awaited()


async def test_lab_general_relay_confirm_refuses_without_recipient(
    mocks: _Mocks,
) -> None:
    # The refusal twin: no reply-target ref and no recent asking manager → the
    # press toasts relay_no_recipient and the screen + row SURVIVE (the refusal
    # runs BEFORE delete-at-press).
    mocks.conductor = _real_conductor()
    row = _relay_row(7)
    mocks.proposals.pending_by_msg_id.return_value = row
    mocks.proposals.get.return_value = row
    mocks.delivered.recent_manager_senders.return_value = []
    cb = _cb()
    cb.message.message_thread_id = None
    state = _state(MemoryStorage(), thread=None)
    await state.set_state(BrainDialogSG.in_dialog)
    await state.set_data(
        {"dialog_msg_ids": [600], "initiator_id": 9001, "pending_proposal_id": 7}
    )
    container = make_async_container(_Deps(mocks))
    handler = _handler(create_lab_dialog_router().callback_query, "on_lab_confirm")
    cb.bot = mocks.bot
    try:
        async with container() as req:
            await handler(
                cb,
                state=state,
                callback_answer=CallbackAnswer(answered=False),
                dishka_container=req,
            )
            await asyncio.sleep(0.05)
    finally:
        await mocks.conductor.shutdown()
        await container.close()
    cb.answer.assert_awaited_once_with(text=ObserverTemplates.relay_no_recipient())
    mocks.bot.delete_messages.assert_not_awaited()  # screen survives
    mocks.proposals.set_fate.assert_not_awaited()  # row survives


async def test_general_runner_pending_files_closure_reads_real_stash(
    mocks: _Mocks,
) -> None:
    # Coverage review #3 (mutation-probed: the runner's _pending_files closure
    # could return [] unnoticed): the LIVE seam built by the General runner must
    # read the REAL FSM stash a glance fork wrote — a RELAY_OUT confirm raised
    # through it carries the stashed file into the typed payload.
    from libs.flows.brain_dialog import ReplyPosted

    mocks.bot.id = 1  # the runner keys FSM state by bot.id — match _state's key
    storage = MemoryStorage()
    state = _state(storage, thread=None)
    await state.update_data(
        pending_files=[
            {
                "file_id": "G9",
                "file_kind": "photo",
                "category": "receipt",
                "marker": "[file 1] receipt",
            }
        ]
    )
    runner = build_lab_batch_runner(_runner_container(mocks, storage))  # type: ignore[arg-type]
    with patch(
        "apps.lab.features.dialog.runner.run_topic_turn",
        AsyncMock(return_value=TurnOutcome.POSTED),
    ) as rtt_gen:
        await runner(
            TopicKey(chat_id=GROUP_ID, thread_id=None),
            (_line(601, "Umumiy savol"),),
            BatchInfo(waited_s=0.0, rebuild_streak=0),
        )
    assert rtt_gen.await_args is not None
    seam = rtt_gen.await_args.args[0].observer_seam
    assert seam is not None
    await seam.on_reply_posted(
        ReplyPosted(
            body="Готово, передал врачу",
            is_confirm=True,
            facts_raw=(
                '{"kind": "relay_out", "recipient": "doctor", "text_ru": "готово"}'
            ),
            msg_ids=(11,),
        )
    )
    payload = mocks.proposals.insert_raise.await_args.kwargs["payload"]
    assert payload.file_ids == ["G9"] and payload.file_kinds == ["photo"]


async def test_lab_press_on_clarify_row_is_refused(mocks: _Mocks) -> None:
    # Post-work fix 2026-07-25 (reviewer BLOCKER): a CLARIFY question never
    # carried a confirm — a press resolving to one (stale UI from the pre-fix
    # restore bug) strips the bogus keyboard and commits NOTHING.
    import structlog.testing

    mocks.conductor = _real_conductor()
    clarify = _prow(3, kind=ObserverProposalKind.CLARIFY)
    mocks.proposals.pending_by_msg_id.return_value = clarify
    cb = _cb()
    cb.message.message_id = 610
    with structlog.testing.capture_logs() as logs:
        await _run_confirm(
            mocks,
            MemoryStorage(),
            {
                "send_id": 5,
                "contact_id": 101,
                "confirm_body": "Javob tayyor",
                "dialog_msg_ids": [600, 601],
                "initiator_id": 9001,
                "pending_proposal_id": 3,
            },
            cb=cb,
        )
        await _wait(lambda: mocks.bot.edit_message_reply_markup.await_count > 0)
    mocks.sink.lab_message.assert_not_awaited()
    mocks.proposals.set_fate.assert_not_awaited()
    strip = mocks.bot.edit_message_reply_markup.await_args
    assert strip.kwargs["message_id"] == 610 and strip.kwargs["reply_markup"] is None
    assert any(
        e["event"] == "observer_confirm_stale_row" and e["kind"] == "clarify"
        for e in logs
    )


async def test_lab_strip_bad_request_never_claims_success(mocks: _Mocks) -> None:
    # Post-work 2026-07-25 (log truthfulness): the strip riding GroupSender hit
    # TelegramBadRequest — the `…_stripped` INFO must NOT fire; the commit
    # still proceeds.
    import structlog.testing
    from aiogram.exceptions import TelegramBadRequest

    mocks.conductor = _real_conductor()
    mocks.proposals.get.return_value = _prow(3)
    mocks.proposals.pending_by_msg_id.return_value = _prow(3)
    mocks.proposals.chain_first_payload.return_value = {"body": "Javob tayyor"}
    mocks.bot.edit_message_reply_markup.side_effect = TelegramBadRequest(
        method=MagicMock(), message="message is not modified"
    )
    cb = _cb()
    cb.message.message_id = 610
    with structlog.testing.capture_logs() as logs:
        await _run_confirm(
            mocks,
            MemoryStorage(),
            {
                "send_id": 5,
                "contact_id": 101,
                "confirm_body": "Javob tayyor",
                "confirm_facts": '{"text_ru": "Ответ готов"}',
                "dialog_msg_ids": [600, 601],
                "initiator_id": 9001,
                "pending_proposal_id": 3,
            },
            cb=cb,
        )
        await _wait(lambda: mocks.sink.lab_message.await_count > 0)
    assert not any(e["event"] == "observer_confirm_keyboard_stripped" for e in logs)
    assert any(e["event"] == "observer_confirm_strip_noop" for e in logs)


async def test_lab_success_restrips_keyboard_under_the_lock(mocks: _Mocks) -> None:
    # T2 press-vs-turn race (post-work 2026-07-25): the locked body re-ISSUES
    # the strip AFTER the fate write (a turn in flight at the press may have
    # restored the keyboard). Spied at the sender seam: when nothing changed
    # in between, GroupSender's own no-op dedup collapses the re-issue — that
    # contract has its own tests.
    from libs.flows.group_confirm import restore_pending_confirm_keyboards

    mocks.conductor = _real_conductor()
    mocks.proposals.get.return_value = _prow(3)
    mocks.proposals.pending_by_msg_id.return_value = _prow(3)
    mocks.proposals.chain_first_payload.return_value = {"body": "Javob tayyor"}
    mocks.proposals.pending_for_topic.return_value = [_prow(3)]
    key = TopicKey(chat_id=GROUP_ID, thread_id=THREAD)
    holding, release = asyncio.Event(), asyncio.Event()

    async def _racing_turn() -> None:
        # The in-flight batch turn: holds the topic lock across the press, then
        # ends POSTED and RESTORES the pending row's button (fate still NULL).
        holding.set()
        await release.wait()
        await restore_pending_confirm_keyboards(
            mocks.proposals, mocks.sender, GROUP_ID, THREAD, log_extra={}
        )

    mocks.conductor.run_exclusive(key, _racing_turn)
    await asyncio.wait_for(holding.wait(), timeout=2)
    state = _state(MemoryStorage())
    await state.set_state(BrainDialogSG.in_dialog)
    await state.set_data(
        {
            "send_id": 5,
            "contact_id": 101,
            "confirm_body": "Javob tayyor",
            "confirm_facts": '{"text_ru": "Ответ готов"}',
            "dialog_msg_ids": [600, 601],
            "initiator_id": 9001,
            "pending_proposal_id": 3,
        }
    )
    container = make_async_container(_Deps(mocks))
    handler = _handler(create_lab_dialog_router().callback_query, "on_lab_confirm")
    cb = _cb()
    cb.bot = mocks.bot
    try:
        async with container() as req:
            # The press lands WHILE the turn is in flight: ack strip now, body
            # queued behind the lock.
            await handler(
                cb,
                state=state,
                callback_answer=CallbackAnswer(answered=False),
                dishka_container=req,
            )
            release.set()  # the turn finishes and restores the keyboard
            await _wait(lambda: mocks.proposals.set_fate.await_count > 0)
            await _wait(lambda: mocks.bot.edit_message_reply_markup.await_count >= 3)
    finally:
        await container.close()
    calls = mocks.bot.edit_message_reply_markup.await_args_list
    # ack strip → racing restore → the body's under-lock RE-STRIP wins.
    assert calls[-1].kwargs["message_id"] == 610
    assert calls[-1].kwargs["reply_markup"] is None
    assert any(c.kwargs["reply_markup"] is not None for c in calls)  # the race


async def test_lab_runner_lifts_then_restores_on_silent_outcome(
    mocks: _Mocks, make_lab_send: Callable[..., LabSend]
) -> None:
    # F2-53 §4 wiring on the LAB runner (post-work 2026-07-25 — a reviewer
    # mutation removed run_turn_with_confirm_lift here and NOTHING went red):
    # lift before the turn; SILENT → the button returns.
    from libs.flows.group_confirm import group_confirm_keyboard

    # A REAL send: the runner composes PLACE off `send.snapshot`, and a bare
    # AsyncMock made that a coroutine (fix-6 T2b surfaced it).
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=THREAD
    )
    mocks.proposals.pending_for_topic.return_value = [_prow(3)]
    runner = build_lab_batch_runner(_runner_container(mocks, MemoryStorage()))  # type: ignore[arg-type]
    with patch(
        "apps.lab.features.dialog.runner.run_topic_turn",
        AsyncMock(return_value=TurnOutcome.SILENT),
    ):
        await runner(
            _KEY, (_line(601, "Ок"),), BatchInfo(waited_s=0.0, rebuild_streak=0)
        )
    calls = mocks.bot.edit_message_reply_markup.await_args_list
    assert calls[0].kwargs["reply_markup"] is None  # lift before the turn
    assert calls[-1].kwargs["reply_markup"] == group_confirm_keyboard()  # restore


async def test_lab_runner_keeps_buttons_lifted_on_failed_outcome(
    mocks: _Mocks, make_lab_send: Callable[..., LabSend]
) -> None:
    # Clarify 5 twin: FAILED → the retry turn owns the restore.
    from libs.flows.group_confirm import group_confirm_keyboard

    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=THREAD
    )
    mocks.proposals.pending_for_topic.return_value = [_prow(3)]
    runner = build_lab_batch_runner(_runner_container(mocks, MemoryStorage()))  # type: ignore[arg-type]
    with patch(
        "apps.lab.features.dialog.runner.run_topic_turn",
        AsyncMock(return_value=TurnOutcome.FAILED),
    ):
        await runner(
            _KEY, (_line(601, "Ок"),), BatchInfo(waited_s=0.0, rebuild_streak=0)
        )
    restored = [
        c
        for c in mocks.bot.edit_message_reply_markup.await_args_list
        if c.kwargs["reply_markup"] == group_confirm_keyboard()
    ]
    assert restored == []


# -- fix-2 ledger 7: every confirm press answers with a toast ----------------


async def test_lab_confirm_press_answers_with_a_toast(mocks: _Mocks) -> None:
    """fix-2 ledger 7 (owner «правильно, тоастом!»): the lab ✅ was the one
    silent confirm — the global CallbackAnswerMiddleware(pre=True) answered it
    with no text before the handler ran, so the operator saw nothing. The
    brain's [[TOAST:]] fires now."""
    mocks.conductor = _real_conductor()
    cb = _cb()
    answer = await _run_confirm(
        mocks,
        MemoryStorage(),
        {
            "send_id": 5,
            "contact_id": 101,
            "confirm_body": "Javob tayyor",
            "confirm_facts": '{"text_ru": "Ответ готов"}',
            "confirm_toast": "Yuboryapman",
            "dialog_msg_ids": [600],
            "initiator_id": 9001,
        },
        cb=cb,
    )
    cb.answer.assert_awaited_once_with(text="Yuboryapman")
    assert answer.disabled is True  # I4 — the middleware never double-answers
    await mocks.conductor.shutdown()


async def test_lab_confirm_toast_falls_back_when_the_brain_skipped_it(
    mocks: _Mocks,
) -> None:
    """No [[TOAST:]] on the turn → the code's own «⏳ Выполняю…»."""
    mocks.conductor = _real_conductor()
    cb = _cb()
    await _run_confirm(
        mocks,
        MemoryStorage(),
        {
            "send_id": 5,
            "contact_id": 101,
            "confirm_body": "Javob tayyor",
            "confirm_facts": '{"text_ru": "Ответ готов"}',
            "dialog_msg_ids": [600],
            "initiator_id": 9001,
        },
        cb=cb,
    )
    cb.answer.assert_awaited_once_with(text=FlowPrompts.brain_doing())
    await mocks.conductor.shutdown()


async def test_general_relay_press_also_toasts(mocks: _Mocks) -> None:
    """The third outcome: a resolvable General relay commit answers too (the
    unresolvable one keeps its own «нет адресата» refusal, asserted above)."""
    mocks.conductor = _real_conductor()
    row = _relay_row(11)
    mocks.proposals.pending_by_msg_id.return_value = row
    mocks.proposals.get.return_value = row
    mocks.proposals.chain_first_payload.return_value = {"body": "javob"}
    mocks.delivered.recent_manager_senders.return_value = [4001]
    cb = _cb()
    cb.message.message_thread_id = None
    state = _state(MemoryStorage(), thread=None)
    await state.set_state(BrainDialogSG.in_dialog)
    await state.set_data(
        {
            "dialog_msg_ids": [600],
            "initiator_id": 9001,
            "pending_proposal_id": 11,
            "confirm_toast": "Yetkazdim",
        }
    )
    container = make_async_container(_Deps(mocks))
    handler = _handler(create_lab_dialog_router().callback_query, "on_lab_confirm")
    cb.bot = mocks.bot
    answer = CallbackAnswer(answered=False)
    try:
        async with container() as req:
            await handler(
                cb, state=state, callback_answer=answer, dishka_container=req
            )
            await _wait(lambda: mocks.proposals.record_relay_sent.await_count > 0)
    finally:
        await mocks.conductor.shutdown()
        await container.close()
    cb.answer.assert_awaited_once_with(text="Yetkazdim")
    assert answer.disabled is True


def test_the_lab_confirm_handler_defers_the_middleware_answer() -> None:
    """The caller's half of the press_toast contract (testing.md §27 — a
    source-grep, not aiogram introspection): without
    `@flags.callback_answer(pre=False)` the middleware answers FIRST with no
    text and every toast in this module dies silently, exactly as it did
    before fix-2."""
    src = (
        Path(__file__).resolve().parents[5]
        / "apps/lab/features/dialog/handlers.py"
    ).read_text(encoding="utf-8")
    assert (
        "@flags.callback_answer(pre=False)\n"
        "    @inject\n"
        "    async def on_lab_confirm(" in src
    )
