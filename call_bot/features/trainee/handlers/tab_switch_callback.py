"""Inline-tab switch callback handler (Phase S5c).

Fires for both [📞 Обзвон] and [💎 Потенциальные] taps; the target tab is
encoded in TabSwitch.to. Handler is thin: parse → coordinator → toast.
"""

from __future__ import annotations

import structlog
from aiogram import Router, flags
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.services.tab_render_coordinator import TabRenderCoordinator
from libs.templates.main_keyboard import TabSwitch

logger = structlog.get_logger(__name__)


async def handle_tab_switch(
    *,
    telegram_id: int,
    callback_data: TabSwitch,
    callback_answer: CallbackAnswer,
    coordinator: TabRenderCoordinator,
) -> None:
    """Extracted for direct test invocation (no Dishka @inject)."""
    result = await coordinator.switch_tab(
        telegram_id,
        target=callback_data.to,
    )
    if result.already_active and result.popup_text is not None:
        callback_answer.text = result.popup_text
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
        coordinator: FromDishka[TabRenderCoordinator],
    ) -> None:
        assert callback.from_user is not None
        await handle_tab_switch(
            telegram_id=callback.from_user.id,
            callback_data=callback_data,
            callback_answer=callback_answer,
            coordinator=coordinator,
        )

    return router
