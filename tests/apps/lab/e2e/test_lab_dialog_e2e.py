"""E2E — lab-dialog failure path (1d Task 24).

The operator's text runs the REAL brain_dialog engine turn (feed_input →
_turn_task) against a mocked LabDialogProcessManager that yields an error
stream: the severity-routed ⚠️ banner lands in the SAME topic, the dialog
reopens for input (busy state cleared), and nothing reaches the sink."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import structlog.testing
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide

from apps.lab.config import LabConfig
from apps.lab.features.dialog.handlers import create_lab_dialog_router
from apps.lab.models.send import LabSend
from apps.lab.providers.dialog import LabDialogProcessManager
from apps.lab.repositories.lab_repo import LabRepository
from libs.flows.brain_dialog import BrainDialogSG
from libs.lab_link import CandidateLabSink
from libs.llm.engine.claude_process_manager import StreamEvent
from libs.llm.engine.claude_runner import drain_pending_streams

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

LAB_ID = 7
GROUP_ID = -1001234567890
THREAD_ID = 42


class _Mocks:
    def __init__(self) -> None:
        self.repo = AsyncMock(spec=LabRepository)
        self.manager = AsyncMock(spec=LabDialogProcessManager)
        self.manager.recorder = None  # ф2: capture off — this test is error-banner only
        self.sink = AsyncMock()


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
                group_id=GROUP_ID,
            )
        }

    @provide(scope=Scope.REQUEST)
    def repo(self) -> LabRepository:
        return self._m.repo

    @provide(scope=Scope.APP)
    def manager(self) -> LabDialogProcessManager:
        return self._m.manager

    @provide(scope=Scope.APP)
    def sink(self) -> CandidateLabSink:
        return self._m.sink


def _error_stream() -> Callable[..., AsyncIterator[StreamEvent]]:
    async def _send(*a: Any, **kw: Any) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="error", text="stream broke mid-turn")

    return _send


@pytest.mark.skip(
    reason="ф5а: the lab text handler is enqueue-only now — this synchronous "
    "engine flow is reworked to drive the conductor (debounce+drain) in Task 15.",
)
async def test_engine_error_banners_and_reopens_input(
    make_lab_send: Callable[..., LabSend],
) -> None:
    mocks = _Mocks()
    mocks.manager.send = _error_stream()
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, topic_thread_id=THREAD_ID, contact_id=101
    )
    container = make_async_container(_Deps(mocks))
    state = FSMContext(
        storage=MemoryStorage(),
        key=StorageKey(bot_id=1, chat_id=GROUP_ID, user_id=9001, thread_id=THREAD_ID),
    )
    msg = MagicMock()
    msg.from_user.id = 9001
    msg.message_id = 600
    msg.bot = AsyncMock()
    msg.chat.id = GROUP_ID
    msg.message_thread_id = THREAD_ID
    msg.text = "Ertaga keladi"
    msg.reply_to_message = None

    router = create_lab_dialog_router()
    handler = next(
        h.callback
        for h in router.message.handlers
        if h.callback.__name__ == "on_lab_dialog_text"
    )
    try:
        with structlog.testing.capture_logs() as logs:
            async with container() as req:
                await handler(msg, state=state, dishka_container=req)
            await drain_pending_streams()
    finally:
        await container.close()

    # the banner landed in the SAME topic (unknown category → the surface's
    # own «could not process» fallback wording, templates.md §14)
    def _text(c: Any) -> str:
        return str(c.kwargs.get("text") or (c.args[1] if len(c.args) > 1 else ""))

    banner_calls = [
        c
        for c in msg.bot.send_message.await_args_list
        # lab surface speaks Uzbek — the fallback's UZ branch
        if "Qayta ishlab" in _text(c) or "⚠️" in _text(c)
    ]
    assert banner_calls, [_text(c) for c in msg.bot.send_message.await_args_list]
    assert all(c.kwargs.get("message_thread_id") == THREAD_ID for c in banner_calls), (
        banner_calls
    )
    # the input reopened (busy state cleared back to in_dialog)
    assert await state.get_state() == BrainDialogSG.in_dialog.state
    # nothing was written through the sink
    mocks.sink.lab_message.assert_not_awaited()
    # the error hit the single choke point (error-topic routing)
    assert any(
        e["event"] == "brain_dialog_claude_error" and e["log_level"] == "error"
        for e in logs
    ), [e["event"] for e in logs]
