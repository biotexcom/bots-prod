"""Lab Q&A composer on the brain_dialog engine (1d Task 15 / №7 / №9).

Direct handler invocation with a dishka container of mocks — the engine
itself is covered by tests/libs/flows/test_brain_dialog.py; here the ADAPTER
contract is under test: topic routing, dialog keys (C4), the deterministic
✅ commit (C-Exec-6), the general-topic deliver-only boundary (C26)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import AsyncContainer, Provider, Scope, make_async_container, provide

from apps.lab.config import LabConfig
from apps.lab.features.dialog.handlers import create_lab_dialog_router
from apps.lab.models.send import LabSend
from apps.lab.providers.dialog import LabDialogProcessManager
from apps.lab.repositories.lab_repo import LabRepository
from libs.flows.brain_dialog import BrainDialogSG
from libs.lab_link import CandidateLabSink
from libs.telegram.group_sender import GroupSender
from tests.apps.lab.services.conftest import _instant

_MODULE = "apps.lab.features.dialog.handlers"

LAB_ID = 7
GROUP_ID = -1001234567890
GENERAL_TOPIC = 88


def _registry() -> dict[int, LabConfig]:
    return {
        LAB_ID: LabConfig(
            lab_id=LAB_ID,
            name="Zilola",
            group_id=GROUP_ID,
            board_topic_id=2,
            general_topic_id=GENERAL_TOPIC,
        )
    }


class _Mocks:
    def __init__(self) -> None:
        self.repo = AsyncMock(spec=LabRepository)
        self.manager = AsyncMock(spec=LabDialogProcessManager)
        self.sink = AsyncMock()
        # The composer posts via the injected GroupSender (not cb.bot) — assert
        # on THIS bot, which the sender wraps.
        self.bot = AsyncMock()
        self.sender = GroupSender(self.bot, sleeper=_instant)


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
    async def sender(self) -> AsyncIterator[GroupSender]:
        yield self._m.sender
        await self._m.sender.stop()


@pytest.fixture
def mocks() -> _Mocks:
    return _Mocks()


@pytest.fixture
async def container(mocks: _Mocks) -> Any:
    c = make_async_container(_Deps(mocks))
    yield c
    await c.close()


@pytest.fixture
def state() -> FSMContext:
    # USER_IN_TOPIC strategy shape: the thread is part of the storage key.
    return FSMContext(
        storage=MemoryStorage(),
        key=StorageKey(bot_id=1, chat_id=GROUP_ID, user_id=9001, thread_id=42),
    )


def _msg(
    *,
    text: str = "Ertaga keladi",
    thread_id: int | None = 42,
    reply_to: int | None = None,
) -> MagicMock:
    msg = MagicMock()
    msg.from_user.id = 9001
    msg.message_id = 600
    msg.bot = AsyncMock()
    msg.chat.id = GROUP_ID
    msg.message_thread_id = thread_id
    msg.text = text
    msg.reply_to_message = (
        MagicMock(message_id=reply_to) if reply_to is not None else None
    )
    return msg


def _cb(msg_id: int = 610) -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 9001
    cb.message.message_id = msg_id
    cb.message.chat.id = GROUP_ID
    cb.message.message_thread_id = 42
    cb.bot = AsyncMock()
    cb.answer = AsyncMock()
    return cb


def _handler(router_event: Any, name: str) -> Any:
    for h in router_event.handlers:
        if h.callback.__name__ == name:
            return h.callback
    raise AssertionError(f"handler {name} not found")


async def _run_text(
    container: AsyncContainer,
    state: FSMContext,
    msg: MagicMock,
) -> AsyncMock:
    router = create_lab_dialog_router()
    handler = _handler(router.message, "on_lab_dialog_text")
    async with container() as req:
        with patch(f"{_MODULE}.feed_input", AsyncMock()) as feed:
            await handler(msg, state=state, dishka_container=req)
    return feed


async def test_operator_text_enters_dialog_and_streams(
    container: AsyncContainer,
    state: FSMContext,
    mocks: _Mocks,
    make_lab_send: Callable[..., LabSend],
) -> None:
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        topic_thread_id=42,
        contact_id=101,
    )
    feed = await _run_text(container, state, _msg(reply_to=333))
    feed.assert_awaited_once()
    assert feed.await_args is not None
    prompt = feed.await_args.kwargs["prompt"]
    assert "ROLE: lab-dialog" in prompt
    assert "PLACE:" in prompt
    assert "INPUT: Ertaga keladi" in prompt
    deps = feed.await_args.args[0]
    assert deps.dialog_key == 5  # C4: girl topic → send_id
    assert deps.target.chat_id == GROUP_ID
    assert deps.target.thread_id == 42
    assert deps.output_language == "uz"
    assert await state.get_state() == BrainDialogSG.in_dialog.state
    data = await state.get_data()
    assert data["reply_target"] == 333  # the Q↔A pairing anchor (C12)


async def test_dialog_key_is_negative_lab_id_in_general_topic(
    container: AsyncContainer,
    mocks: _Mocks,
) -> None:
    # item 15: girl-less general Q&A now lives in the General thread (1).
    from libs.topics.topic_service import GENERAL_THREAD_ID

    state = FSMContext(
        storage=MemoryStorage(),
        key=StorageKey(
            bot_id=1, chat_id=GROUP_ID, user_id=9001, thread_id=GENERAL_THREAD_ID
        ),
    )
    feed = await _run_text(container, state, _msg(thread_id=GENERAL_THREAD_ID))
    assert feed.await_args is not None
    deps = feed.await_args.args[0]
    assert deps.dialog_key == -LAB_ID  # C4: unique per manager instance
    mocks.repo.by_thread.assert_not_awaited()


async def test_unknown_topic_ignored(
    container: AsyncContainer, state: FSMContext, mocks: _Mocks
) -> None:
    mocks.repo.by_thread.return_value = None  # no live send on this thread
    feed = await _run_text(container, state, _msg())
    feed.assert_not_awaited()
    assert await state.get_state() is None


async def test_second_turn_sends_input_only(
    container: AsyncContainer,
    state: FSMContext,
    mocks: _Mocks,
    make_lab_send: Callable[..., LabSend],
) -> None:
    mocks.repo.by_thread.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        topic_thread_id=42,
        contact_id=101,
    )
    await state.set_state(BrainDialogSG.in_dialog)
    await state.set_data({"first_turn_done": True, "send_id": 5})
    feed = await _run_text(container, state, _msg(text="Tushundim"))
    assert feed.await_args is not None
    prompt = feed.await_args.kwargs["prompt"]
    assert prompt == "INPUT: Tushundim"


async def _run_confirm(
    container: AsyncContainer, state: FSMContext
) -> tuple[MagicMock, AsyncMock]:
    router = create_lab_dialog_router()
    handler = _handler(router.callback_query, "on_lab_confirm")
    cb = _cb()
    async with container() as req:
        with patch(f"{_MODULE}.delete_messages_chunked", AsyncMock()) as deleter:
            await handler(cb, state=state, dishka_container=req)
    return cb, deleter


async def test_confirm_commits_sink_and_posts_final(
    container: AsyncContainer, state: FSMContext, mocks: _Mocks
) -> None:
    await state.set_state(BrainDialogSG.in_dialog)
    await state.set_data(
        {
            "send_id": 5,
            "contact_id": 101,
            "reply_target": 333,
            "confirm_body": "Javob tayyor",
            "confirm_facts": '{"text_ru": "Ответ готов"}',
            "dialog_msg_ids": [600, 601],
        }
    )
    _, deleter = await _run_confirm(container, state)
    sent = mocks.bot.send_message.await_args_list[0].kwargs
    assert sent["chat_id"] == GROUP_ID
    assert sent["message_thread_id"] == 42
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
    deleter.assert_awaited_once()  # drafts + UI die, the final message stays
    assert await state.get_state() is None


async def test_general_topic_composer_posts_without_sink(
    container: AsyncContainer, mocks: _Mocks
) -> None:
    # C26 (owner-accepted): the composer still runs — clean UZ posted — but
    # NO sink event, NO badge for a girl-less general message.
    state = FSMContext(
        storage=MemoryStorage(),
        key=StorageKey(
            bot_id=1, chat_id=GROUP_ID, user_id=9001, thread_id=GENERAL_TOPIC
        ),
    )
    await state.set_state(BrainDialogSG.in_dialog)
    await state.set_data(
        {
            "send_id": None,
            "contact_id": None,
            "confirm_body": "Umumiy javob",
            "confirm_facts": '{"text_ru": "Общий ответ"}',
            "dialog_msg_ids": [600],
        }
    )
    _, _deleter = await _run_confirm(container, state)
    mocks.bot.send_message.assert_awaited()
    mocks.sink.lab_message.assert_not_awaited()
    assert await state.get_state() is None


async def test_confirm_sink_failure_keeps_dialog_open(
    container: AsyncContainer, state: FSMContext, mocks: _Mocks
) -> None:
    mocks.sink.lab_message.side_effect = RuntimeError("db down")
    await state.set_state(BrainDialogSG.in_dialog)
    await state.set_data(
        {
            "send_id": 5,
            "contact_id": 101,
            "confirm_body": "Javob",
            "confirm_facts": '{"text_ru": "Ответ"}',
            "dialog_msg_ids": [600],
        }
    )
    _cb, deleter = await _run_confirm(container, state)
    deleter.assert_not_awaited()  # no false "all done" cleanup
    assert await state.get_state() == BrainDialogSG.in_dialog.state


async def test_setup_attaches_group_guard() -> None:
    # C23 sanctioned deviation: access = the board's TopicGroupGuard, not
    # ManagerAccessMiddleware — a non-whitelisted user never reaches handlers.
    from apps.lab.features.dialog import setup

    container = AsyncMock()
    container.get.return_value = _registry()
    router = await setup(container)
    assert router.name == "lab_dialog"
    assert router.message.outer_middleware  # guard attached
    assert router.callback_query.outer_middleware
