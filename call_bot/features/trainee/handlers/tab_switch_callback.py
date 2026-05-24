"""Inline-tab switch callback handler (Phase S5c).

Fires for both [📞 Обзвон] and [💎 Потенциальные] taps; the target tab is
encoded in TabSwitch.to. Handler is thin: parse → coordinator → toast.
"""

from __future__ import annotations

import asyncio

import structlog
from aiogram import Bot, Router, flags
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.services.tab_render_coordinator import TabRenderCoordinator
from libs.templates.main_keyboard import TabSwitch
from qa.features.qa_assistant.states import QASg

logger = structlog.get_logger(__name__)

_pending_qa_deletes: set[asyncio.Task[None]] = set()


async def _delete_qa_messages(bot: Bot, telegram_id: int, msg_ids: list[int]) -> None:
    for i in range(0, len(msg_ids), 100):
        batch = msg_ids[i : i + 100]
        try:
            await bot.delete_messages(chat_id=telegram_id, message_ids=batch)
        except (TelegramBadRequest, TelegramNotFound):
            logger.debug(
                "qa_cleanup_delete_failed", tid=telegram_id, batch_size=len(batch)
            )


def _fire_and_forget_qa_delete(bot: Bot, telegram_id: int, msg_ids: list[int]) -> None:
    task = asyncio.create_task(
        _delete_qa_messages(bot, telegram_id, msg_ids),
        name=f"qa-delete-{telegram_id}",
    )
    _pending_qa_deletes.add(task)
    task.add_done_callback(_pending_qa_deletes.discard)


async def handle_tab_switch(
    *,
    telegram_id: int,
    callback_data: TabSwitch,
    callback_answer: CallbackAnswer,
    coordinator: TabRenderCoordinator,
    state: FSMContext,
    bot: Bot,
) -> None:
    """Extracted for direct test invocation (no Dishka @inject)."""
    result = await coordinator.switch_tab(
        telegram_id,
        target=callback_data.to,
    )
    if result.popup_text is not None:
        callback_answer.text = result.popup_text

    if result.entering_qa:
        await state.set_state(QASg.waiting_question)

    if result.leaving_qa:
        await state.clear()
        if result.cleanup_msg_ids:
            _fire_and_forget_qa_delete(bot, telegram_id, result.cleanup_msg_ids)

    logger.info(
        "tab_switch_callback",
        telegram_id=telegram_id,
        target=callback_data.to,
        already_active=result.already_active,
    )


def create_tab_switch_callback_router() -> Router:
    router = Router(name="trainee_tab_switch_callback")

    @router.callback_query(TabSwitch.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_tab_switch(
        callback: CallbackQuery,
        callback_data: TabSwitch,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        coordinator: FromDishka[TabRenderCoordinator],
    ) -> None:
        assert callback.from_user is not None
        assert callback.bot is not None
        await handle_tab_switch(
            telegram_id=callback.from_user.id,
            callback_data=callback_data,
            callback_answer=callback_answer,
            coordinator=coordinator,
            state=state,
            bot=callback.bot,
        )

    return router
