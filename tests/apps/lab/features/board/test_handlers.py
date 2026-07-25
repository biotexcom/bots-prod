"""Board callback handlers — integration via MockTelegramBot (supergroup)."""

from collections.abc import AsyncIterator, Callable
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.callback_answer import CallbackAnswerMiddleware
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import (
    AiogramMiddlewareData,
    AiogramProvider,
    setup_dishka,
)

from apps.lab.config import LabConfig
from apps.lab.features.board import intake_batch
from apps.lab.features.board.handlers import create_board_router
from apps.lab.features.board.render import card_keyboard
from apps.lab.models.enums import LabProgram, LabSendStatus
from apps.lab.models.send import LabSend
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.board_service import BoardService
from apps.lab.services.lab_intake_service import LabIntakeService
from apps.lab.services.send_service import SendService
from libs.core.i18n import _lang_var
from libs.telegram.group_sender import GroupSender
from tests.apps.lab.services.conftest import _instant
from tests.mock_server import MockTelegramBot

OPERATOR = 555
GROUP_ID = -1001234567890
BOARD_TOPIC_ID = 2


@pytest.fixture(autouse=True)
def _fast_intake_collector(monkeypatch: pytest.MonkeyPatch) -> None:
    # The burst collector's quiet window must not real-sleep in tests; its
    # module-level state is process-local — reset per test.
    monkeypatch.setattr(intake_batch, "_QUIET_WINDOW_S", 0)
    for store in (
        intake_batch._BURSTS,
        intake_batch._SEND_LOCKS,
        intake_batch._BATCH_TASKS,
    ):
        store.clear()


class MockHolder:
    def __init__(self) -> None:
        self.board = AsyncMock(spec=BoardService)
        self.send_svc = AsyncMock(spec=SendService)
        self.repo = AsyncMock(spec=LabRepository)
        self.repo.by_thread.return_value = None  # default: no live send
        self.intake = AsyncMock(spec=LabIntakeService)
        self.registry = {
            7: LabConfig(
                lab_id=7,
                name="Lab",
                group_id=GROUP_ID,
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

    @provide
    def repo(self) -> LabRepository:
        return self._holder.repo

    @provide
    def intake(self) -> LabIntakeService:
        return self._holder.intake

    @provide
    def sender(self, data: AiogramMiddlewareData) -> GroupSender:
        # Wrap the SAME update bot the handler would post through, so group
        # sends still reach the mock server (real production wraps the APP Bot).
        return GroupSender(data["bot"], sleeper=_instant)


@pytest.fixture
def holder() -> MockHolder:
    return MockHolder()


@pytest_asyncio.fixture
async def dp(holder: MockHolder) -> AsyncIterator[Dispatcher]:
    dp = Dispatcher(storage=MemoryStorage())
    # @flags.callback_answer(pre=False) handlers need the middleware to inject
    # `callback_answer` (production wires this in create_dp).
    dp.callback_query.middleware(CallbackAnswerMiddleware(pre=True))
    dp.include_router(create_board_router())
    container = make_async_container(_MockProvider(holder), AiogramProvider())
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()


def _board_kb(
    make_lab_send: Callable[..., LabSend],
    *,
    status: str = "announced",
    program: LabProgram = LabProgram.DONOR,
) -> tuple[LabSend, InlineKeyboardMarkup]:
    _lang_var.set("uz")
    send = make_lab_send(send_id=5, lab_id=7, status=status, program=program)
    return send, card_keyboard(
        send, place="board", expanded=False, collected=False, jump_url=None
    )


async def _seed_card(bot: MockTelegramBot, kb: InlineKeyboardMarkup) -> int:
    msg = await bot.bot.send_photo(
        chat_id=GROUP_ID,
        message_thread_id=BOARD_TOPIC_ID,
        photo="passport",
        caption="🤰 · card",
        reply_markup=kb,
    )
    return msg.message_id


async def test_topic_list_toggle_edits_pinned_card(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
    # Clicking the pinned TOPIC card's [📋] routes to toggle_topic_card and edits
    # that card's caption in place (its own scope — never the board card).
    _lang_var.set("uz")
    send = make_lab_send(
        send_id=5, lab_id=7, status="arrived", program=LabProgram.DONOR
    )
    topic_kb = card_keyboard(
        send, place="topic", expanded=False, collected=False, jump_url=None
    )
    expanded_kb = card_keyboard(
        send, place="topic", expanded=True, collected=False, jump_url=None
    )
    holder.board.toggle_topic_card.return_value = ("🤰 · card\n\n⬜ AMG", expanded_kb)
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=99,
    ) as bot:
        await _seed_card(bot, topic_kb)
        await bot.click_button_by_text("📋 Ro'yxat")
        holder.board.toggle_topic_card.assert_awaited_once_with(5, show=True)
        last = bot.get_last_bot_message()
        assert last is not None and last.reply_markup is not None
        texts = [b["text"] for row in last.reply_markup["inline_keyboard"] for b in row]
        assert texts == ["📋 Yashirish"]  # flipped to the hide (expanded) button


async def test_arrive_shows_confirm_row(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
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
        assert last is not None and last.reply_markup is not None
        texts = [b["text"] for row in last.reply_markup["inline_keyboard"] for b in row]
        assert any("Ha" in t for t in texts)  # confirm row appeared
    holder.send_svc.mark_came.assert_not_awaited()  # no DB write on the swap


async def test_confirm_came_calls_mark_came(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
    _lang_var.set("uz")
    send = make_lab_send(send_id=5, lab_id=7, status="announced")
    from apps.lab.features.board.render import confirm_keyboard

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


async def test_cancel_restores_action_row_without_db_write(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
    # ◀ Yo'q backs out of the confirm row: it re-renders the action keyboard via
    # toggle_list() — show OMITTED restores the PERSISTED expand state and
    # writes NOTHING to the DB (F2-54: backing out must not force-collapse).
    _lang_var.set("uz")
    send, action_kb = _board_kb(make_lab_send)
    from apps.lab.features.board.render import confirm_keyboard

    holder.board.toggle_list.return_value = ("🤰 · card", action_kb)
    confirm_kb = confirm_keyboard(send.id, "came")
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=BOARD_TOPIC_ID,
    ) as bot:
        await _seed_card(bot, confirm_kb)
        await bot.click_button_by_text("◀ Yo'q")
    holder.board.toggle_list.assert_awaited_once_with(5)
    holder.send_svc.mark_came.assert_not_awaited()
    holder.send_svc.mark_no_show.assert_not_awaited()


async def test_list_toggle_calls_service(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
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


async def test_topic_click_opens_repaints_and_toasts(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
    # 🔵 press: open_topic + refresh_board_keyboard, NO transient jump post
    # (fix-2 §4.10 — the button IS the link).
    _send, kb = _board_kb(make_lab_send, status="arrived")
    holder.board.open_topic.return_value = 88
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
        assert bot.get_message_count() == before  # no transient post
    holder.board.open_topic.assert_awaited_once_with(5, operator_id=OPERATOR)
    holder.board.refresh_board_keyboard.assert_awaited_once_with(5)


async def test_topic_click_flood_toasts_retry_seconds(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
    from aiogram.exceptions import TelegramRetryAfter

    _send, kb = _board_kb(make_lab_send, status="arrived")
    holder.board.open_topic.side_effect = TelegramRetryAfter(
        method=None,  # type: ignore[arg-type]
        message="flood",
        retry_after=17,
    )
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=BOARD_TOPIC_ID,
    ) as bot:
        await _seed_card(bot, kb)
        await bot.click_button_by_text("📂 Mavzu")
    holder.board.refresh_board_keyboard.assert_not_awaited()  # open failed → no repaint


async def test_premature_file_replies_not_arrived(
    dp: Dispatcher, holder: MockHolder
) -> None:
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=99,  # a personal topic, not the board topic
    ) as bot:
        await bot.send_photo("some-file")
        last = bot.get_last_bot_message()
        assert last is not None and last.text is not None and "🔴" in last.text
    holder.intake.intake_file.assert_not_called()


async def test_general_thread_file_routes_to_general_intake(
    dp: Dispatcher, holder: MockHolder, monkeypatch: pytest.MonkeyPatch
) -> None:
    # f8c row 30: a file in the General thread (thread_id None) is glanced via the
    # girl-less General path — NOT the girl-topic intake, NOT a «not arrived» reply.
    import asyncio
    from datetime import datetime

    from apps.lab.features.board import handlers as board_handlers
    from libs.core.timezone import TASHKENT

    # Freeze the business clock so the event stamp is deterministic (timezone.md /
    # testing.md #16): the handler stamps `ts=now_tashkent()` on the General event.
    frozen = datetime(2026, 7, 20, 9, 0, tzinfo=TASHKENT)
    monkeypatch.setattr(board_handlers, "now_tashkent", lambda: frozen)

    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=None,  # the General thread
    ) as bot:
        await bot.send_photo("gen-file")
        while board_handlers._GENERAL_FILE_TASKS:  # drain the supervised task
            await asyncio.gather(
                *board_handlers._GENERAL_FILE_TASKS, return_exceptions=True
            )
            await asyncio.sleep(0)
    holder.intake.intake_general_file.assert_called_once()
    kwargs = holder.intake.intake_general_file.call_args.kwargs
    assert kwargs["file_id"] == "gen-file"
    assert kwargs["ts"] == frozen.isoformat()
    holder.intake.intake_file.assert_not_called()


async def test_file_in_arrived_topic_routes_to_intake(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
    holder.repo.by_thread.return_value = make_lab_send(
        send_id=5, lab_id=7, status=LabSendStatus.ARRIVED.value
    )
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=99,
    ) as bot:
        await bot.send_photo("some-file")
        await intake_batch.drain_pending_batch_intake()  # flush the burst collector
    holder.intake.intake_file.assert_called_once()
    assert holder.intake.intake_file.call_args.kwargs["send_id"] == 5
    assert holder.intake.intake_file.call_args.kwargs["mime"] == "image/jpeg"


async def test_video_in_arrived_topic_routes_to_intake(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
    holder.repo.by_thread.return_value = make_lab_send(
        send_id=5, lab_id=7, status=LabSendStatus.ARRIVED.value
    )
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=99,
    ) as bot:
        await bot.send_video("vid-file")
        await intake_batch.drain_pending_batch_intake()  # flush the burst collector
    holder.intake.intake_file.assert_called_once()
    assert holder.intake.intake_file.call_args.kwargs["file_kind"] == "video"
    assert holder.intake.intake_file.call_args.kwargs["mime"] == "video/mp4"


async def test_video_no_longer_refused(
    dp: Dispatcher, holder: MockHolder, make_lab_send: Callable[..., LabSend]
) -> None:
    holder.repo.by_thread.return_value = make_lab_send(
        send_id=5, lab_id=7, status=LabSendStatus.ARRIVED.value
    )
    async with MockTelegramBot(
        dp,
        user_id=OPERATOR,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=99,
    ) as bot:
        await bot.send_video("vid-file")
        await intake_batch.drain_pending_batch_intake()
        last = bot.get_last_bot_message()
        # the old "🎞 Video not accepted" refusal must NOT appear
        assert "hozircha qabul qilinmaydi" not in ((last and last.text) or "")
