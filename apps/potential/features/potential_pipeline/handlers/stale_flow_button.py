"""Catch-all for stale flow-step buttons — `fls:` clicks no live flow claimed.

A confirm card / error banner / ❓ screen can outlive its flow (/start
mid-dialog, FSM Redis TTL 7 d, bot restart). Live flows always claim their
clicks first: every CANCEL and CONFIRM handler is state-filtered (handlers.md
§34 pattern; BOTH drift-locked by test_cancel_handlers_have_state_filter.py)
and the parent-level edit handler claims every EDIT (its registration is
drift-locked too) — so a click reaching this router belongs to a DEAD flow.
Strip the lying keyboard (best-effort), send the session-expired notice
(logging.md §5's no-dead-silence principle; the stale click itself is expected
behaviour, hence INFO, not ERROR). MUST be the FINAL include_router in
register_all: aiogram tries sub-routers in include order (include-order
drift-locked in tests/.../test_stale_flow_button.py).
"""

from __future__ import annotations

import contextlib

import structlog
from aiogram import Router
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from libs.flows.text_input_llm import FlowStepCb

logger = structlog.get_logger(__name__)


async def on_stale_flow_button(
    cb: CallbackQuery,
    state: FSMContext,
    callback_data: FlowStepCb,
) -> None:
    assert cb.from_user is not None
    assert cb.bot is not None
    fsm_state = await state.get_state()
    logger.info(
        "normalizer_stale_flow_button",
        tid=cb.from_user.id,
        step=callback_data.step.value,
        fsm_state=fsm_state,
    )
    # Strip is best-effort: skipped when the message is ABSENT; an
    # InaccessibleMessage still strips fine via the bot-level call (it carries
    # message_id — do NOT "simplify" to cb.message.edit_reply_markup, which
    # InaccessibleMessage lacks). A strip failure must never abort the notice
    # — the notice is the load-bearing part.
    if cb.message is not None:
        with contextlib.suppress(
            TelegramBadRequest, TelegramNotFound, TelegramForbiddenError
        ):
            await cb.bot.edit_message_reply_markup(
                chat_id=cb.from_user.id,
                message_id=cb.message.message_id,
                reply_markup=None,
            )
    await cb.bot.send_message(
        chat_id=cb.from_user.id, text=MainCardTemplates.popup_session_expired()
    )
    # Deliberately NO FSM cleanup (the flow is already dead; clearing could
    # wipe a different live flow's scratch) and NO message delete (the note
    # text is the manager's context — only the buttons lie). The click is
    # answered by the global CallbackAnswerMiddleware(pre=True).


def create_stale_flow_button_router() -> Router:
    router = Router(name="stale_flow_button")
    # NO step filter and NO state filter — by include order this only ever
    # sees clicks every live (state-filtered) handler already declined.
    router.callback_query.register(on_stale_flow_button, FlowStepCb.filter())
    return router
