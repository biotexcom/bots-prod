"""Tests for manager management sub-router — pure functions + integration."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from call_bot.features.topic import setup as setup_topic
from call_bot.features.topic.callbacks import ManagerActionCallback, TopicMenuCallback
from call_bot.features.topic.handlers.trainee_list import (
    build_card_keyboard,
    build_card_text,
    build_list_page,
)
from libs.config import get_settings
from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from libs.repositories.protocols import (
    ManagerActiveWriter,
    ManagerAuthChecker,
    ManagerListReader,
)
from tests.mock_server import MockTelegramBot

# Use real settings from .env.test for middleware chat_id/thread_id matching
_settings = get_settings()
OWNER_GROUP_ID = _settings.call.topic_group_id
OWNER_THREAD_ID = _settings.call.topic_thread_id
OWNER_TG_ID = 123456789


def _make_owner() -> Manager:
    return Manager(
        id=1,
        telegram_id=OWNER_TG_ID,
        name="Owner",
        real_name=None,
        role=ManagerRole.OWNER,
        is_active=True,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def _make_manager(
    *,
    manager_id: int = 10,
    telegram_id: int = 111222,
    name: str = "Test",
    real_name: str | None = "Иванова Анна Петровна",
    is_active: bool = True,
    role: ManagerRole = ManagerRole.TRAINEE,
) -> Manager:
    return Manager(
        id=manager_id,
        telegram_id=telegram_id,
        name=name,
        real_name=real_name,
        role=role,
        is_active=is_active,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


# ── Pure function tests ─────────────────────────────────────────


class TestBuildListPage:
    def test_empty_list_text(self) -> None:
        text, _kb = build_list_page([], page=0)
        assert "Список пуст" in text

    def test_empty_list_keyboard(self) -> None:
        _text, kb = build_list_page([], page=0)
        assert len(kb.inline_keyboard) == 0

    def test_single_manager_text(self) -> None:
        managers = [_make_manager()]
        text, _kb = build_list_page(managers, page=0)
        assert "Иванова А.П." in text
        assert "✅" in text

    def test_inactive_manager_text(self) -> None:
        managers = [_make_manager(is_active=False)]
        text, _kb = build_list_page(managers, page=0)
        assert "❌" in text

    def test_pagination_header(self) -> None:
        managers = [_make_manager(manager_id=i, telegram_id=i) for i in range(15)]
        text, _kb = build_list_page(managers, page=0)
        assert "стр. 1/2" in text

    def test_second_page_text(self) -> None:
        managers = [_make_manager(manager_id=i, telegram_id=i) for i in range(15)]
        text, _kb = build_list_page(managers, page=1)
        assert "стр. 2/2" in text
        assert "11." in text

    def test_buttons_for_each_manager(self) -> None:
        managers = [
            _make_manager(manager_id=1),
            _make_manager(manager_id=2, telegram_id=222),
        ]
        _text, kb = build_list_page(managers, page=0)
        assert len(kb.inline_keyboard) == 2

    def test_no_pagination_single_page(self) -> None:
        managers = [_make_manager()]
        _text, kb = build_list_page(managers, page=0)
        assert len(kb.inline_keyboard) == 1

    def test_pagination_arrows(self) -> None:
        managers = [_make_manager(manager_id=i, telegram_id=i) for i in range(15)]
        _text, kb = build_list_page(managers, page=0)
        assert len(kb.inline_keyboard) == 11
        nav_row = kb.inline_keyboard[-1]
        assert len(nav_row) == 1
        assert "▶️" in nav_row[0].text

    def test_both_arrows_middle_page(self) -> None:
        managers = [_make_manager(manager_id=i, telegram_id=i) for i in range(25)]
        _text, kb = build_list_page(managers, page=1)
        nav_row = kb.inline_keyboard[-1]
        assert len(nav_row) == 2
        assert "◀️" in nav_row[0].text
        assert "▶️" in nav_row[1].text


class TestBuildCardText:
    def test_shows_manager_info(self) -> None:
        manager = _make_manager()
        text = build_card_text(manager)
        assert "Иванова А.П." in text
        assert "111222" in text
        assert "Активна" in text


class TestBuildCardKeyboard:
    def test_active_shows_deactivate(self) -> None:
        manager = _make_manager(is_active=True)
        kb = build_card_keyboard(manager, page=0)
        texts = [btn.text for row in kb.inline_keyboard for btn in row]
        assert any("Деактивировать" in t for t in texts)
        assert any("К списку" in t for t in texts)

    def test_inactive_shows_activate(self) -> None:
        manager = _make_manager(is_active=False)
        kb = build_card_keyboard(manager, page=0)
        texts = [btn.text for row in kb.inline_keyboard for btn in row]
        assert any("Активировать" in t for t in texts)


# ── Integration tests ────────────────────────────────────────────


class MockHolder:
    def __init__(self) -> None:
        self.manager_auth = AsyncMock(spec=ManagerAuthChecker)
        self.manager_list = AsyncMock(spec=ManagerListReader)
        self.manager_writer = AsyncMock(spec=ManagerActiveWriter)
        self.storage = AsyncMock(spec=BaseStorage)
        self.trainee_session = AsyncMock(spec=RedisTraineeSession)
        self.call_state = AsyncMock(spec=RedisCallState)
        self.manager_auth.get_by_telegram_id.side_effect = lambda tid: (
            _make_owner() if tid == OWNER_TG_ID else None
        )
        self.manager_list.get_all.return_value = [
            _make_manager(manager_id=10, telegram_id=111, name="M1"),
            _make_manager(manager_id=20, telegram_id=222, name="M2", is_active=False),
        ]
        self.manager_list.get_by_id.return_value = _make_manager(manager_id=10)
        self.manager_writer.update_active.return_value = _make_manager(
            manager_id=10, is_active=False
        )
        self.storage.get_data.return_value = {}


class _MockProvider(Provider):
    scope = Scope.REQUEST

    def __init__(self, holder: MockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def manager_auth(self) -> ManagerAuthChecker:
        return self._holder.manager_auth

    @provide
    def manager_list(self) -> ManagerListReader:
        return self._holder.manager_list

    @provide
    def manager_writer(self) -> ManagerActiveWriter:
        return self._holder.manager_writer

    @provide
    def storage(self) -> BaseStorage:
        return self._holder.storage

    @provide
    def trainee_session(self) -> RedisTraineeSession:
        return self._holder.trainee_session

    @provide
    def call_state(self) -> RedisCallState:
        return self._holder.call_state


@pytest.fixture
def holder() -> MockHolder:
    return MockHolder()


@pytest_asyncio.fixture
async def dp(holder: MockHolder) -> AsyncIterator[Dispatcher]:
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(setup_topic())
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()


def _bot_kwargs() -> dict[str, Any]:
    return {
        "chat_id": OWNER_GROUP_ID,
        "chat_type": "supergroup",
        "message_thread_id": OWNER_THREAD_ID,
        "user_id": OWNER_TG_ID,
    }


class TestTraineeFiltering:
    """Phase 25.1: get_all() should filter to role=TRAINEE only."""

    @pytest.mark.asyncio
    async def test_owner_excluded_from_list(
        self, dp: Dispatcher, holder: MockHolder
    ) -> None:
        """Owner role is NOT shown in trainee list."""
        holder.manager_list.get_all.return_value = [
            _make_owner(),  # role=OWNER — should be filtered out
            _make_manager(manager_id=10, telegram_id=111, name="M1"),
        ]
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                TopicMenuCallback(action="managers").pack(),
                message_id=1,
            )
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            # Owner "Owner" should NOT appear, only "M1"
            assert "Owner" not in last.text
            assert "Иванова А.П." in last.text

    @pytest.mark.asyncio
    async def test_only_trainees_shown(
        self, dp: Dispatcher, holder: MockHolder
    ) -> None:
        """Only TRAINEE role managers appear in list."""
        holder.manager_list.get_all.return_value = [
            _make_owner(),  # OWNER
            Manager(
                id=50,
                telegram_id=555,
                name="Accountant",
                real_name=None,
                role=ManagerRole.ACCOUNTANT,
                is_active=True,
                created_at=datetime(2026, 1, 1, tzinfo=UTC),
            ),
        ]
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                TopicMenuCallback(action="managers").pack(),
                message_id=1,
            )
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Список пуст" in last.text


class TestManagersMenuButton:
    @pytest.mark.asyncio
    async def test_managers_button_sends_list(
        self, dp: Dispatcher, holder: MockHolder
    ) -> None:
        """Owner clicks Managers -> list message sent."""
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                TopicMenuCallback(action="managers").pack(), message_id=1
            )
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Менеджеры" in last.text
            holder.manager_list.get_all.assert_called_once()

    @pytest.mark.asyncio
    async def test_managers_button_empty_list(
        self, dp: Dispatcher, holder: MockHolder
    ) -> None:
        """Empty list -> shows empty message."""
        holder.manager_list.get_all.return_value = []
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                TopicMenuCallback(action="managers").pack(), message_id=1
            )
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Список пуст" in last.text


class TestManagerDetail:
    @pytest.mark.asyncio
    async def test_detail_sends_card(self, dp: Dispatcher, holder: MockHolder) -> None:
        """Click manager button -> card message sent."""
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                ManagerActionCallback(action="detail", manager_id=10, page=0).pack(),
                message_id=1,
            )
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Иванова А.П." in last.text
            holder.manager_list.get_by_id.assert_called_once_with(10)


class TestManagerDeactivate:
    @pytest.mark.asyncio
    async def test_deactivate_calls_writer(
        self, dp: Dispatcher, holder: MockHolder
    ) -> None:
        """Deactivate button -> update_active called."""
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                ManagerActionCallback(
                    action="deactivate", manager_id=10, page=0
                ).pack(),
                message_id=1,
            )
            holder.manager_writer.update_active.assert_called_once_with(
                10, is_active=False
            )

    @pytest.mark.asyncio
    async def test_deactivate_clears_fsm(
        self, dp: Dispatcher, holder: MockHolder
    ) -> None:
        """Deactivate -> clears trainee FSM via storage."""
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                ManagerActionCallback(
                    action="deactivate", manager_id=10, page=0
                ).pack(),
                message_id=1,
            )
            # Storage was used to clear FSM
            holder.storage.set_state.assert_called()
            holder.storage.set_data.assert_called()


class TestManagerActivate:
    @pytest.mark.asyncio
    async def test_activate_calls_writer(
        self, dp: Dispatcher, holder: MockHolder
    ) -> None:
        """Activate button -> update_active called."""
        holder.manager_writer.update_active.return_value = _make_manager(
            manager_id=10, is_active=True
        )
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            await bot.click_button(
                ManagerActionCallback(action="activate", manager_id=10, page=0).pack(),
                message_id=1,
            )
            holder.manager_writer.update_active.assert_called_once_with(
                10, is_active=True
            )
