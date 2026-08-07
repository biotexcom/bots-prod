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
from apps.lab.providers.dialog import LAB_OPEN_QUESTION, LabDialogProcessManager
from apps.lab.repositories.lab_partners_repo import LabPartnersRepository
from apps.lab.repositories.lab_repo import LabRepository
from libs.flows.brain_dialog import BrainDialogSG
from libs.flows.delivered_refs import DeliveredKind, DeliveredRef, DeliveredRefsRepo
from libs.flows.observer_proposals import (
    ObserverProposalKind,
    ObserverProposalsRepo,
    ProposalConfidence,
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
from libs.llm.hooks.claim_guard import OpenQuestion
from libs.telegram.group_sender import GroupSender
from tests.apps.lab.conftest import one_room
from tests.apps.lab.services.conftest import _instant
from tests.mock_server.helpers import topic_storage_key

LAB_ID = 7
GROUP_ID = -1001234567890
THREAD = 42
_KEY = TopicKey(chat_id=GROUP_ID, thread_id=THREAD)


def _registry() -> dict[int, LabConfig]:
    return {LAB_ID: LabConfig(lab_id=LAB_ID, name="Zilola", rooms=one_room(GROUP_ID))}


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


@pytest.fixture
def mocks() -> _Mocks:
    return _Mocks()


def _msg(
    *,
    text: str = "Ertaga keladi",
    thread_id: int | None = THREAD,
    reply_to: int | None = None,
    reply_from_bot: bool = True,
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
    # T40: a line only enters the conductor when it is ADDRESSED to the bot.
    # A quoted message therefore defaults to one the BOT wrote, which is the
    # plainest form of that — a test that means «two humans talking» passes
    # `reply_from_bot=False`.
    if reply_to is None:
        msg.reply_to_message = None
    else:
        quoted = MagicMock(message_id=reply_to, text="вопрос")
        quoted.from_user.id = msg.bot.id if reply_from_bot else 7777
        msg.reply_to_message = quoted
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
    # T40: an unaddressed line is mirrored and dropped — the enqueue path is
    # the ADDRESSED one, so this exercises a reply to the bot.
    conductor = await _run_text(mocks, _msg(reply_to=444))
    conductor.submit.assert_awaited_once()
    key, line = conductor.submit.await_args.args
    assert key == _KEY
    assert isinstance(line, TopicLine)
    assert line.surface == "lab_operator"
    assert line.from_id == 9001
    # lab-one §4.1: the lab writing in her topic resets the 5h quiet clock.
    mocks.repo.touch_activity.assert_awaited_once_with(5)


async def test_dead_girl_topic_is_ignored(mocks: _Mocks) -> None:
    mocks.repo.by_thread.return_value = None
    conductor = await _run_text(mocks, _msg())
    conductor.submit.assert_not_awaited()
    # …and a topic with no live send never touches a clock that is not hers.
    mocks.repo.touch_activity.assert_not_awaited()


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


async def test_open_question_reaches_the_context_var_before_the_turn(
    mocks: _Mocks, make_lab_send: Callable[..., LabSend]
) -> None:
    # lab-one §4.6: the Stop hook's relay-duty belt (claim_guard.RelayDutyCheck)
    # reads LAB_OPEN_QUESTION, never the runner directly — if `_open_question_for`
    # is not computed and stamped BEFORE the turn runs, the whole belt goes
    # silently inert. The manager is fully mocked everywhere else in this file,
    # so a dropped/broken `.set()` call would be invisible to every other test.
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=THREAD
    )
    mocks.proposals.latest_confirmed_relay_at.return_value = None
    mocks.delivered.manager_msg_ids_since.return_value = [555]

    await _run_batch(mocks, MemoryStorage(), (_line(600, "Tayyor"),))

    assert LAB_OPEN_QUESTION.get() == OpenQuestion(frozenset({555}))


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
            await handler(cb, state=state, callback_answer=answer, dishka_container=req)
            await asyncio.sleep(0.05)  # the commit runs off-handler
    finally:
        await container.close()
    return answer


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


def test_lab_edit_and_cancel_handlers_are_gone() -> None:
    # F2-53 §5: the ✏️/◀ proposal-card world retires in groups — only CONFIRM
    # survives on the lab router; nothing deletes a group message.

    src = Path("apps/lab/features/dialog/handlers.py").read_text(encoding="utf-8")
    assert "FlowStepAction.EDIT" not in src
    assert "FlowStepAction.CANCEL" not in src
    assert "delete_messages" not in src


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


def _line_at(message_id: int) -> TopicLine:
    return TopicLine(
        message_id=message_id,
        from_id=9001,
        text="Yo'q, almashtirmadim",
        surface="lab_operator",
        ts="2026-08-05T12:00:00",
    )


async def test_the_runner_wires_the_mixup_answer_seam() -> None:
    """lab-dob-cross-check §4.6a: the worker's own-words answer reaches CODE
    through the shared fate hook, not through a button."""
    from apps.lab.features.dialog.runner import _lab_observer_seam

    seams: dict[str, Any] = {}

    def _capture(**kwargs: Any) -> Any:
        seams.update(kwargs)
        return AsyncMock()

    with patch(
        "apps.lab.features.dialog.runner.build_reply_fate_hook", side_effect=_capture
    ):
        await _lab_observer_seam(
            AsyncMock(),
            AsyncMock(spec=FSMContext),
            TopicKey(chat_id=-100, thread_id=7),
            {"send_id": 5, "contact_id": 101},
            (_line_at(1),),
            frozenset(),
        )

    assert seams["seams"].mixup_answer is not None


async def test_the_seam_stays_unwired_without_a_bound_send() -> None:
    # Nothing to re-run — the failure must be «no answer round», never a
    # KeyError inside the hook.
    from apps.lab.features.dialog.runner import _lab_observer_seam

    seams: dict[str, Any] = {}

    def _capture(**kwargs: Any) -> Any:
        seams.update(kwargs)
        return AsyncMock()

    with patch(
        "apps.lab.features.dialog.runner.build_reply_fate_hook", side_effect=_capture
    ):
        await _lab_observer_seam(
            AsyncMock(),
            AsyncMock(spec=FSMContext),
            TopicKey(chat_id=-100, thread_id=7),
            {},
            (_line_at(1),),
            frozenset(),
        )

    assert seams["seams"].mixup_answer is None
