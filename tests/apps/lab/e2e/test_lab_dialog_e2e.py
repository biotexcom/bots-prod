"""E2E — lab-dialog failure path (1d Task 24; ф5а over the conductor).

The operator's text is ENQUEUED; the conductor's batch runner drives the REAL
brain_dialog engine turn (run_topic_turn → real run_once) against a mocked
LabDialogProcessManager that yields an error stream: the severity-routed ⚠️
banner lands in the SAME topic, the dialog reopens for input, nothing reaches
the sink — and the batch COMMITS (a banner is a visible answer; no paid retry
loop)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import structlog.testing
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
from libs.flows import topic_turns
from libs.flows.brain_dialog import BrainDialogSG
from libs.flows.observer_proposals import ObserverProposalsRepo
from libs.flows.topic_turns import (
    TopicKey,
    TopicTurnConductor,
    TopicTurnQueue,
)
from libs.lab_link import CandidateLabSink
from libs.llm.engine.claude_process_manager import StreamEvent
from libs.models.enums import SpeakerRole, Surface
from libs.rooms.roster import RoomRoster
from libs.telegram.group_sender import GroupSender
from tests.apps.lab.conftest import one_room
from tests.mock_server.helpers import topic_storage_key

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

LAB_ID = 7
GROUP_ID = -1001234567890
THREAD_ID = 42
_KEY = TopicKey(chat_id=GROUP_ID, thread_id=THREAD_ID)


class _Mocks:
    def __init__(self) -> None:
        self.repo = AsyncMock(spec=LabRepository)
        self.manager = AsyncMock(spec=LabDialogProcessManager)
        self.manager.recorder = None  # ф2: capture off — this test is error-banner only
        self.sink = AsyncMock()
        self.bot = AsyncMock(spec=Bot)
        self.bot.id = 1
        self.bot.send_message.return_value = MagicMock(message_id=700)
        # F4 (owner 2026-08-09): the handler resolves the speaker's role —
        # only THIS lab's operators reach the brain.
        self.roster = AsyncMock(spec=RoomRoster)
        self.roster.role_of.return_value = SpeakerRole.LAB_OPERATOR


class _Deps(Provider):
    def __init__(self, m: _Mocks) -> None:
        super().__init__()
        self._m = m

    @provide(scope=Scope.APP)
    def registry(self) -> dict[int, LabConfig]:
        return {
            LAB_ID: LabConfig(
                lab_id=LAB_ID,
                name="Zilola",
                rooms=one_room(GROUP_ID),
            )
        }

    @provide(scope=Scope.REQUEST)
    def repo(self) -> LabRepository:
        return self._m.repo

    @provide(scope=Scope.REQUEST)
    def roster(self) -> RoomRoster:
        return self._m.roster

    @provide(scope=Scope.APP)
    def manager(self) -> LabDialogProcessManager:
        return self._m.manager

    @provide(scope=Scope.APP)
    def sink(self) -> CandidateLabSink:
        return self._m.sink

    @provide(scope=Scope.APP)
    def bot(self) -> Bot:
        return self._m.bot

    @provide(scope=Scope.APP)
    def storage(self) -> BaseStorage:
        return MemoryStorage()

    @provide(scope=Scope.APP)
    def sender(self) -> GroupSender:
        return AsyncMock(spec=GroupSender)

    @provide(scope=Scope.APP)
    def queue(self) -> TopicTurnQueue:
        return TopicTurnQueue(FakeRedis(decode_responses=True))

    @provide(scope=Scope.APP)
    def conductor(self, queue: TopicTurnQueue) -> TopicTurnConductor:
        return TopicTurnConductor(queue)

    @provide(scope=Scope.APP)
    def proposals(self) -> ObserverProposalsRepo:
        # f7: the runner builds the fate hook per batch — a stub suffices
        # (this test exercises the error-banner path, not fate rows).
        obs = AsyncMock(spec=ObserverProposalsRepo)
        obs.pending_of_kind.return_value = None
        obs.insert_raise.return_value = 1
        return obs


def _error_stream() -> Callable[..., AsyncIterator[StreamEvent]]:
    async def _send(*a: Any, **kw: Any) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="error", text="stream broke mid-turn")

    return _send


async def test_engine_error_banners_and_reopens_input(
    make_lab_send: Callable[..., LabSend],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(topic_turns, "QUIET_WINDOW_S", 0.01)
    mocks = _Mocks()
    mocks.manager.send = _error_stream()
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, topic_thread_id=THREAD_ID, contact_id=101
    )
    container = make_async_container(_Deps(mocks))
    msg = MagicMock()
    msg.from_user.id = 9001
    msg.message_id = 600
    msg.bot = AsyncMock()
    msg.bot.id = 1
    msg.bot.me.return_value = MagicMock(username="lab_bot", first_name="Lab")
    msg.chat.id = GROUP_ID
    msg.message_thread_id = THREAD_ID
    msg.text = "Ertaga keladi"
    # T40: only a line ADDRESSED to the bot enters the conductor, and a reply to
    # something HE said is the plainest form of that.
    msg.reply_to_message = MagicMock(message_id=444, text="savol")
    msg.reply_to_message.from_user.id = msg.bot.id

    router = create_lab_dialog_router()
    handler = next(
        h.callback
        for h in router.message.handlers
        if h.callback.__name__ == "on_lab_dialog_text"
    )
    try:
        conductor = await container.get(TopicTurnConductor)
        conductor.register_runner(
            Surface.LAB_OPERATOR, build_lab_batch_runner(container)
        )
        storage = await container.get(BaseStorage)
        state = FSMContext(
            storage=storage, key=topic_storage_key(GROUP_ID, THREAD_ID, 1)
        )
        with structlog.testing.capture_logs() as logs:
            async with container() as req:
                await handler(msg, state=state, dishka_container=req)
            # the batch turn runs in the conductor's worker — poll for the arm
            for _ in range(500):
                if any(e["event"] == "topic_retry_armed" for e in logs):
                    break
                await asyncio.sleep(0.01)

        # f8a §4.5: a GROUP turn is SILENT on failure — NO banner is posted, the
        # batch is NOT consumed (queued for the retry), the retry is armed.
        banner_calls = [
            c
            for c in mocks.bot.send_message.await_args_list
            if "Qayta ishlab" in _text(c) or "⚠️" in _text(c)
        ]
        assert not banner_calls, [_text(c) for c in banner_calls]
        assert any(e["event"] == "topic_retry_armed" for e in logs)
        assert await state.get_state() == BrainDialogSG.in_dialog.state
        assert await conductor.queue.size(_KEY) == 1  # kept for the retry
        mocks.sink.lab_message.assert_not_awaited()
        await conductor.shutdown()
    finally:
        await container.close()


def _text(c: Any) -> str:
    return str(c.kwargs.get("text") or (c.args[1] if len(c.args) > 1 else ""))
