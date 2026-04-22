"""Manager management flow — sub-router for topic feature."""

import asyncio
import contextlib
import math
from itertools import batched

import structlog
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import BaseStorage, StorageKey
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.features.topic.callbacks import ManagerActionCallback, TopicMenuCallback
from call_bot.features.topic.templates import TraineeListTemplates
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from libs.common.message_tracker import FSMMessageTracker
from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from libs.repositories.protocols import ManagerActiveWriter, ManagerListReader

logger = structlog.get_logger(__name__)

_PAGE_SIZE = 10
_LIST = "mgr_list"
_CARD = "mgr_card"


async def _get_trainees(reader: ManagerListReader) -> list[Manager]:
    """Fetch all managers and filter to trainees only."""
    all_managers = await reader.get_all()
    return [m for m in all_managers if m.role == ManagerRole.TRAINEE]


# ── Pure functions (testable) ────────────────────────────────────


def _page_slice(
    managers: list[Manager], page: int
) -> tuple[list[tuple[int, Manager, str]], int]:
    """Compute page data: [(index, manager, display_name), ...] and total_pages."""
    total_pages = math.ceil(len(managers) / _PAGE_SIZE) if managers else 1
    start = page * _PAGE_SIZE
    page_managers = managers[start : start + _PAGE_SIZE]
    items = [
        (
            i,
            m,
            TraineeListTemplates.format_name(
                pseudonym=m.pseudonym,
                real_name=m.real_name,
            ),
        )
        for i, m in enumerate(page_managers, start=start + 1)
    ]
    return items, total_pages


def _build_text(
    items: list[tuple[int, Manager, str]], page: int, total_pages: int
) -> str:
    """Build text from pre-computed page items."""
    header = TraineeListTemplates.manager_list_header(
        page=page + 1,
        total_pages=total_pages,
    )
    body = "\n".join(
        TraineeListTemplates.manager_list_item(
            index=i,
            display_name=display_name,
            is_active=m.is_active,
        )
        for i, m, display_name in items
    )
    return f"{header}\n{body}"


def _build_keyboard(
    items: list[tuple[int, Manager, str]], page: int, total_pages: int
) -> InlineKeyboardMarkup:
    """Build keyboard from pre-computed page items."""
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text=f"{i}. {display_name}",
                callback_data=ManagerActionCallback(
                    action="detail", manager_id=m.id, page=page
                ).pack(),
            )
        ]
        for i, m, display_name in items
    ]

    # Pagination arrows
    nav_buttons: list[InlineKeyboardButton] = []
    if page > 0:
        prev_cb = ManagerActionCallback(action="list", page=page - 1)
        nav_buttons.append(InlineKeyboardButton(text="◀️", callback_data=prev_cb.pack()))
    if page < total_pages - 1:
        next_cb = ManagerActionCallback(action="list", page=page + 1)
        nav_buttons.append(InlineKeyboardButton(text="▶️", callback_data=next_cb.pack()))
    if nav_buttons:
        rows.append(nav_buttons)

    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_list_page(
    managers: list[Manager], page: int
) -> tuple[str, InlineKeyboardMarkup]:
    """Build text + keyboard for manager list (single pass over page data)."""
    if not managers:
        return (
            TraineeListTemplates.manager_list_empty(),
            InlineKeyboardMarkup(inline_keyboard=[]),
        )
    items, total_pages = _page_slice(managers, page)
    return (
        _build_text(items, page, total_pages),
        _build_keyboard(items, page, total_pages),
    )


def build_card_text(manager: Manager) -> str:
    """Build text for manager card message."""
    display_name = TraineeListTemplates.format_name(
        pseudonym=manager.pseudonym, real_name=manager.real_name
    )
    return TraineeListTemplates.manager_card(
        display_name=display_name,
        telegram_id=manager.telegram_id,
        role=manager.role.value,
        is_active=manager.is_active,
    )


def build_card_keyboard(manager: Manager, page: int) -> InlineKeyboardMarkup:
    """Build inline keyboard for manager card."""
    rows: list[list[InlineKeyboardButton]] = []

    if manager.is_active:
        rows.append(
            [
                InlineKeyboardButton(
                    text=TraineeListTemplates.btn_deactivate(),
                    callback_data=ManagerActionCallback(
                        action="deactivate", manager_id=manager.id, page=page
                    ).pack(),
                )
            ]
        )
    else:
        rows.append(
            [
                InlineKeyboardButton(
                    text=TraineeListTemplates.btn_activate(),
                    callback_data=ManagerActionCallback(
                        action="activate", manager_id=manager.id, page=page
                    ).pack(),
                )
            ]
        )

    rows.append(
        [
            InlineKeyboardButton(
                text=TraineeListTemplates.btn_back_to_list(),
                callback_data=ManagerActionCallback(action="back", page=page).pack(),
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _clear_trainee_fsm(
    storage: BaseStorage, bot_id: int, telegram_id: int
) -> None:
    """Clear FSM + aiogram-dialog state for a trainee in Redis."""
    base_key = StorageKey(bot_id=bot_id, chat_id=telegram_id, user_id=telegram_id)
    await storage.set_state(base_key, state=None)
    await storage.set_data(base_key, data={})

    stack_key = StorageKey(
        bot_id=bot_id,
        chat_id=telegram_id,
        user_id=telegram_id,
        destiny="aiogd:stack:main",
    )
    stack_data = await storage.get_data(stack_key)
    intent_ids: list[str] = stack_data.get("intents", [])
    await storage.set_data(stack_key, data={})

    if intent_ids:
        async with asyncio.TaskGroup() as tg:
            for intent_id in intent_ids:
                tg.create_task(
                    storage.set_data(
                        StorageKey(
                            bot_id=bot_id,
                            chat_id=telegram_id,
                            user_id=telegram_id,
                            destiny=f"aiogd:context:{intent_id}",
                        ),
                        data={},
                    )
                )


async def _cleanup_trainee_data(
    bot: Bot,
    telegram_id: int,
    storage: BaseStorage,
    trainee_session: RedisTraineeSession,
    call_state_repo: RedisCallState,
) -> None:
    """Delete tracked messages + clear all Redis/FSM state for deactivated trainee.

    Presentation-layer helper — needs Bot for delete_messages (can't be a service).
    """
    msg_ids = await trainee_session.get_msg_ids(telegram_id)
    if msg_ids:
        for chunk in batched(msg_ids, 100, strict=False):
            with contextlib.suppress(TelegramAPIError):
                await bot.delete_messages(telegram_id, list(chunk))
        logger.info(
            "trainee_messages_deleted",
            telegram_id=telegram_id,
            count=len(msg_ids),
        )

    await _clear_trainee_fsm(storage, bot.id, telegram_id)
    await trainee_session.reset(telegram_id)
    await call_state_repo.reset(telegram_id)


async def _edit_or_send(
    tracker: FSMMessageTracker,
    bot: Bot,
    chat_id: int,
    text: str,
    kb: InlineKeyboardMarkup,
    name: str,
    *,
    message_thread_id: int | None = None,
) -> None:
    """Edit existing named message, or send new + track."""
    msg_id = await tracker.get_named(name)
    if msg_id:
        try:
            await bot.edit_message_text(
                text, chat_id=chat_id, message_id=msg_id, reply_markup=kb
            )
            return
        except TelegramAPIError:
            pass
    sent = await bot.send_message(
        chat_id, text, reply_markup=kb, message_thread_id=message_thread_id
    )
    await tracker.track_named(name, sent.message_id)


async def _refresh_list(
    tracker: FSMMessageTracker,
    bot: Bot,
    chat_id: int,
    managers: list[Manager],
    page: int,
) -> None:
    """Edit the list message with fresh data."""
    list_msg_id = await tracker.get_named(_LIST)
    if list_msg_id:
        text, kb = build_list_page(managers, page=page)
        with contextlib.suppress(TelegramAPIError):
            await bot.edit_message_text(
                text, chat_id=chat_id, message_id=list_msg_id, reply_markup=kb
            )


# ── Router factory ───────────────────────────────────────────────


def create_router() -> Router:
    """Create manager management sub-router with all handlers."""
    router = Router(name="topic_trainee_list")

    @router.callback_query(TopicMenuCallback.filter(F.action == "managers"))
    @inject
    async def on_managers(
        callback: CallbackQuery,
        state: FSMContext,
        manager_reader: FromDishka[ManagerListReader],
    ) -> None:
        """Send manager list message."""
        msg = callback.message
        assert isinstance(msg, Message)
        assert callback.bot is not None

        managers = await _get_trainees(manager_reader)
        text, kb = build_list_page(managers, page=0)

        tracker = FSMMessageTracker(state)
        sent = await callback.bot.send_message(
            msg.chat.id,
            text,
            reply_markup=kb,
            message_thread_id=msg.message_thread_id,
        )
        await tracker.track_named(_LIST, sent.message_id)
        await callback.answer()

    @router.callback_query(ManagerActionCallback.filter(F.action == "list"))
    @inject
    async def on_manager_page(
        callback: CallbackQuery,
        callback_data: ManagerActionCallback,
        manager_reader: FromDishka[ManagerListReader],
    ) -> None:
        """Edit list message for pagination."""
        msg = callback.message
        assert isinstance(msg, Message)

        managers = await _get_trainees(manager_reader)
        text, kb = build_list_page(managers, page=callback_data.page)

        await msg.edit_text(text, reply_markup=kb)
        await callback.answer()

    @router.callback_query(ManagerActionCallback.filter(F.action == "detail"))
    @inject
    async def on_manager_detail(
        callback: CallbackQuery,
        callback_data: ManagerActionCallback,
        state: FSMContext,
        manager_reader: FromDishka[ManagerListReader],
    ) -> None:
        """Send or edit card message for a specific manager."""
        msg = callback.message
        assert isinstance(msg, Message)
        assert callback.bot is not None

        manager = await manager_reader.get_by_id(callback_data.manager_id)
        if manager is None:
            await callback.answer(
                TraineeListTemplates.manager_not_found(),
                show_alert=False,
            )
            return

        text = build_card_text(manager)
        kb = build_card_keyboard(manager, page=callback_data.page)
        tracker = FSMMessageTracker(state)
        await _edit_or_send(
            tracker,
            callback.bot,
            msg.chat.id,
            text,
            kb,
            _CARD,
            message_thread_id=msg.message_thread_id,
        )

        await callback.answer()

    @router.callback_query(ManagerActionCallback.filter(F.action == "back"))
    async def on_back_to_list(
        callback: CallbackQuery,
        state: FSMContext,
    ) -> None:
        """Delete card message."""
        msg = callback.message
        assert isinstance(msg, Message)
        assert callback.bot is not None

        tracker = FSMMessageTracker(state)
        await tracker.delete_named(_CARD, callback.bot, chat_id=msg.chat.id)
        await callback.answer()

    @router.callback_query(ManagerActionCallback.filter(F.action == "deactivate"))
    @inject
    async def on_manager_deactivate(
        callback: CallbackQuery,
        callback_data: ManagerActionCallback,
        state: FSMContext,
        manager_reader: FromDishka[ManagerListReader],
        manager_writer: FromDishka[ManagerActiveWriter],
        storage: FromDishka[BaseStorage],
        trainee_session: FromDishka[RedisTraineeSession],
        call_state_repo: FromDishka[RedisCallState],
    ) -> None:
        """Deactivate manager, clear Redis FSM + session, refresh UI."""
        msg = callback.message
        assert isinstance(msg, Message)
        assert callback.bot is not None

        updated = await manager_writer.update_active(
            callback_data.manager_id, is_active=False
        )
        logger.info("trainee_deactivated", manager_id=callback_data.manager_id)

        await _cleanup_trainee_data(
            callback.bot,
            updated.telegram_id,
            storage,
            trainee_session,
            call_state_repo,
        )

        tracker = FSMMessageTracker(state)
        await tracker.delete_named(_CARD, callback.bot, chat_id=msg.chat.id)

        managers = await _get_trainees(manager_reader)
        page = callback_data.page
        await _refresh_list(tracker, callback.bot, msg.chat.id, managers, page)

        await callback.answer(
            TraineeListTemplates.manager_deactivated(),
            show_alert=False,
        )

    @router.callback_query(ManagerActionCallback.filter(F.action == "activate"))
    @inject
    async def on_manager_activate(
        callback: CallbackQuery,
        callback_data: ManagerActionCallback,
        state: FSMContext,
        manager_reader: FromDishka[ManagerListReader],
        manager_writer: FromDishka[ManagerActiveWriter],
    ) -> None:
        """Activate manager, refresh UI."""
        msg = callback.message
        assert isinstance(msg, Message)
        assert callback.bot is not None

        await manager_writer.update_active(callback_data.manager_id, is_active=True)
        logger.info("trainee_activated", manager_id=callback_data.manager_id)

        tracker = FSMMessageTracker(state)
        await tracker.delete_named(_CARD, callback.bot, chat_id=msg.chat.id)

        managers = await _get_trainees(manager_reader)
        page = callback_data.page
        await _refresh_list(tracker, callback.bot, msg.chat.id, managers, page)

        await callback.answer(
            TraineeListTemplates.manager_activated(),
            show_alert=False,
        )

    return router
