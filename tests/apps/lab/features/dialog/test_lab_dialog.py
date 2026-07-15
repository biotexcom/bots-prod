"""ф5а T10: the lab Q&A composer on the conductor — the text handler is
enqueue-only, the batch runner composes the raw-line prompt, and the ✅ commit
(C-Exec-6) runs OFF-handler under the topic lock."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import structlog
from aiogram import Bot
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from fakeredis.aioredis import FakeRedis

from apps.lab.config import LabConfig
from apps.lab.features.dialog.handlers import create_lab_dialog_router
from apps.lab.features.dialog.runner import build_lab_batch_runner
from apps.lab.models.send import LabSend
from apps.lab.providers.dialog import LabDialogProcessManager
from apps.lab.repositories.lab_repo import LabRepository
from libs.flows.brain_dialog import BrainDialogSG
from libs.flows.topic_turns import (
    SYNTHETIC_CONFIRM_PRESS,
    BatchInfo,
    TopicKey,
    TopicLine,
    TopicTurnConductor,
    TopicTurnQueue,
    TurnOutcome,
)
from libs.lab_link import CandidateLabSink
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import GENERAL_THREAD_ID
from tests.apps.lab.services.conftest import _instant
from tests.mock_server.helpers import topic_storage_key

LAB_ID = 7
GROUP_ID = -1001234567890
THREAD = 42
_KEY = TopicKey(chat_id=GROUP_ID, thread_id=THREAD)


def _registry() -> dict[int, LabConfig]:
    return {LAB_ID: LabConfig(lab_id=LAB_ID, name="Zilola", group_id=GROUP_ID)}


class _Mocks:
    def __init__(self) -> None:
        self.repo = AsyncMock(spec=LabRepository)
        self.manager = AsyncMock(spec=LabDialogProcessManager)
        self.sink = AsyncMock()
        self.bot = AsyncMock()
        self.sender = GroupSender(self.bot, sleeper=_instant)
        self.conductor: TopicTurnConductor = AsyncMock(spec=TopicTurnConductor)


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
    assert "INPUT:\nErtaga keladi" in prompt  # RAW, no attribution
    assert "yana (reply to: «вопрос»)" in prompt
    deps = rtt.await_args.args[0]
    assert deps.dialog_key == 5  # C4: girl topic → send_id
    assert deps.output_language == "uz"


async def test_first_batch_captures_the_expected_line(
    mocks: _Mocks, make_lab_send: Callable[..., LabSend]
) -> None:
    # ф6 T14: a fresh send (all panel slots empty) → the ОЖИДАЕТСЯ line rides
    # the first-turn prompt AND lands in brain_dialogs.context.expected.
    from apps.lab.models.snapshot import build_initial_snapshot

    snap = build_initial_snapshot("surrogate", "Каримова").model_dump(mode="json")
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=THREAD,
        contact_id=101, snapshot=snap,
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
    mocks: _Mocks, storage: BaseStorage, data: dict[str, Any]
) -> None:
    state = _state(storage)
    await state.set_state(BrainDialogSG.in_dialog)
    await state.set_data(data)
    container = make_async_container(_Deps(mocks))
    handler = _handler(create_lab_dialog_router().callback_query, "on_lab_confirm")
    try:
        async with container() as req:
            await handler(_cb(), state=state, dishka_container=req)
            await asyncio.sleep(0.05)  # the commit runs off-handler
    finally:
        await container.close()


async def test_stale_lab_confirm_re_queues_the_press_and_strips_keyboard(
    mocks: _Mocks,
) -> None:
    # ф6 T15: a ✅ that lands with lines buffered → honest toast, keyboard pulled,
    # and the press re-queued as an INPUT line; the commit never runs.
    mocks.conductor = _real_conductor()
    key = TopicKey(chat_id=GROUP_ID, thread_id=THREAD)
    await mocks.conductor.queue.push(
        key,
        TopicLine(
            message_id=700, from_id=9001, text="yana savol",
            surface="lab_operator", ts="2026-07-14T10:40:00+05:00",
        ),
    )
    state = _state(MemoryStorage())
    await state.set_state(BrainDialogSG.in_dialog)
    await state.set_data({"send_id": 5, "confirm_body": "Javob", "initiator_id": 9001})
    cb = _cb()
    container = make_async_container(_Deps(mocks))
    handler = _handler(create_lab_dialog_router().callback_query, "on_lab_confirm")
    with structlog.testing.capture_logs() as logs:
        try:
            async with container() as req:
                await handler(cb, state=state, dishka_container=req)
                # the keyboard-strip rides the GroupSender queue (off-handler)
                await _wait(lambda: mocks.bot.edit_message_reply_markup.await_count > 0)
        finally:
            await container.close()
    # stripped through GroupSender (no direct group I/O — drift-locked)
    assert mocks.bot.edit_message_reply_markup.await_args.kwargs["reply_markup"] is None
    queued = await mocks.conductor.queue.peek(key, 10)
    assert any(ln.text == SYNTHETIC_CONFIRM_PRESS for ln in queued)
    assert any(e["event"] == "synthetic_confirm_line_enqueued" for e in logs)
    mocks.sink.lab_message.assert_not_awaited()  # never committed


async def test_confirm_commits_sink_and_posts_final_off_handler(mocks: _Mocks) -> None:
    mocks.conductor = _real_conductor()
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
    )
    await _wait(lambda: mocks.sink.lab_message.await_count > 0)
    sent = mocks.bot.send_message.await_args_list[0].kwargs
    assert sent["chat_id"] == GROUP_ID
    assert sent["text"] == "Javob tayyor"
    mocks.sink.lab_message.assert_awaited_once_with(
        contact_id=101,
        send_id=5,
        text_uz="Javob tayyor",
        text_ru="Ответ готов",
        file_ids=[],
        reply_to_message_id=333,
        created_by=9001,
    )
    await mocks.conductor.shutdown()


async def test_confirm_with_queued_lines_is_skipped_stale(mocks: _Mocks) -> None:
    mocks.conductor = _real_conductor()
    await mocks.conductor.queue.push(_KEY, _line(700, "ещё"))
    with structlog.testing.capture_logs() as logs:
        await _run_confirm(
            mocks,
            MemoryStorage(),
            {
                "send_id": 5,
                "contact_id": 101,
                "confirm_body": "Javob",
                "confirm_facts": "{}",
                "dialog_msg_ids": [600],
                "initiator_id": 9001,
            },
        )
    mocks.sink.lab_message.assert_not_awaited()
    assert any(e["event"] == "topic_confirm_skipped_stale" for e in logs)
    await mocks.conductor.shutdown()


async def test_confirm_sink_failure_keeps_dialog_open(mocks: _Mocks) -> None:
    mocks.conductor = _real_conductor()
    mocks.sink.lab_message.side_effect = RuntimeError("db down")
    storage = MemoryStorage()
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
        },
    )
    await _wait(lambda: mocks.sink.lab_message.await_count > 0)
    assert await _state(storage).get_state() == BrainDialogSG.in_dialog.state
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
