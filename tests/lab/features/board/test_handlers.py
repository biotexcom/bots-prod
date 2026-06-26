"""Board callback handlers — integration via MockTelegramBot (supergroup)."""

from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from libs.i18n import _lang_var
from libs.lab_registry import LabConfig
from lab.features.board.handlers import create_board_router
from lab.features.board.render import keyboard
from lab.models.enums import LabProgram
from lab.services.board_service import BoardService
from lab.services.send_service import SendService
from tests.mock_server import MockTelegramBot

OPERATOR = 555
GROUP_ID = -1001234567890
BOARD_TOPIC_ID = 2


class MockHolder:
    def __init__(self) -> None:
        self.board = AsyncMock(spec=BoardService)
        self.send_svc = AsyncMock(spec=SendService)
        self.registry = {
            7: LabConfig(
                lab_id=7,
                name="Lab",
                group_id=GROUP_ID,
                board_topic_id=BOARD_TOPIC_ID,
                panel="surrogate",
            )
        }


class _MockProvider(Provider):
    scope = Scope.REQUEST

    def __init__(self, holder: MockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def board(self) -> BoardService:
        return self._holder.board

    @provide
    def send_svc(self) -> SendService:
        return self._holder.send_svc

    @provide
    def registry(self) -> dict[int, LabConfig]:
        return self._holder.registry


@pytest.fixture
def holder() -> MockHolder:
    return MockHolder()


@pytest_asyncio.fixture
async def dp(holder: MockHolder):
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(create_board_router())
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()


def _board_kb(make_lab_send, *, status="announced", program=LabProgram.DONOR):
    _lang_var.set("uz")
    send = make_lab_send(id=5, lab_id=7, status=status, program=program)
    return send, keyboard(send, show_panel=False)


async def _seed_card(bot: MockTelegramBot, kb) -> int:
    msg = await bot.bot.send_photo(
        chat_id=GROUP_ID,
        message_thread_id=BOARD_TOPIC_ID,
        photo="passport",
        caption="🤰 · card",
        reply_markup=kb,
    )
    return msg.message_id


async def test_arrive_shows_confirm_row(dp, holder, make_lab_send) -> None:
    _send, kb = _board_kb(make_lab_send)
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=BOARD_TOPIC_ID,
    ) as bot:
        await _seed_card(bot, kb)
        await bot.click_button_by_text("✅ Keldi")
        last = bot.get_last_bot_message()
        texts = [
            b["text"]
            for row in last.reply_markup["inline_keyboard"]
            for b in row
        ]
        assert any("Ha" in t for t in texts)  # confirm row appeared
    holder.send_svc.mark_came.assert_not_awaited()  # no DB write on the swap


async def test_confirm_came_calls_mark_came(dp, holder, make_lab_send) -> None:
    _lang_var.set("uz")
    send = make_lab_send(id=5, lab_id=7, status="announced")
    from lab.features.board.render import confirm_keyboard

    kb = confirm_keyboard(send.id, "came")
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=BOARD_TOPIC_ID,
    ) as bot:
        await _seed_card(bot, kb)
        await bot.click_button_by_text("✅ Ha, keldi")
    holder.send_svc.mark_came.assert_awaited_once_with(5, operator_id=OPERATOR)


async def test_list_toggle_calls_service(dp, holder, make_lab_send) -> None:
    _send, kb = _board_kb(make_lab_send)
    holder.board.toggle_list.return_value = ("🤰 · card\n\n⬜ AMH", kb)
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=BOARD_TOPIC_ID,
    ) as bot:
        await _seed_card(bot, kb)
        await bot.click_button_by_text("📋 Ro'yxat")
    holder.board.toggle_list.assert_awaited_once_with(5, show=True)


async def test_topic_posts_jump_link(dp, holder, make_lab_send) -> None:
    _send, kb = _board_kb(make_lab_send, status="arrived")
    holder.board.open_topic.return_value = 88
    holder.board.jump_link.return_value = "https://t.me/c/1234567890/88"
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=BOARD_TOPIC_ID,
    ) as bot:
        await _seed_card(bot, kb)
        before = bot.get_message_count()
        await bot.click_button_by_text("📂 Mavzu")
        assert bot.get_message_count() > before
    holder.board.open_topic.assert_awaited_once_with(5, operator_id=OPERATOR)


async def test_premature_file_replies_not_arrived(dp, holder) -> None:
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=99,  # a personal topic, not the board topic
    ) as bot:
        await bot.send_photo("some-file")
        last = bot.get_last_bot_message()
        assert last is not None and "🔴" in last.text
