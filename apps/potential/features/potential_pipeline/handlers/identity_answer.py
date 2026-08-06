"""The manager's PRESS on an identity confrontation (queue №3, C19 (a)).

A number means «это она» and links that candidate; «✖️ Совпадений нет» refutes
every candidate the message listed. Either way the keyboard is stripped, so a
second press cannot re-answer a settled question — it gets a toast instead.

Registered on the EXISTING `potential_pipeline` parent router, so it inherits
`ManagerAccessMiddleware` + `PrivateChatFilter` and needs no access layer of its
own (`middleware.md`'s feature checklist).
"""

from __future__ import annotations

import contextlib

import structlog
from aiogram import F, Router, flags
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from apps.potential.features.potential_pipeline.callbacks import IdentityAnswerCb
from apps.potential.features.potential_pipeline.templates import (
    identity_confrontation as tpl,
)
from apps.potential.repositories.redis_potential_session import (
    RedisPotentialSession,
)
from apps.potential.services.identity_answer_service import IdentityAnswerService

logger = structlog.get_logger(__name__)

# Stripping the lying keyboard is best-effort; the ANSWER is already committed by
# then, so a stale/deleted message must not turn it into an error (handlers.md §18).
_STRIP_ERRORS = (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError)


def create_identity_answer_router() -> Router:
    router = Router(name="potential_identity_answer")

    @router.callback_query(IdentityAnswerCb.filter(F.act == "pick"))
    @flags.callback_answer(pre=False)
    @inject
    async def on_pick(
        cb: CallbackQuery,
        callback_data: IdentityAnswerCb,
        callback_answer: CallbackAnswer,
        identity_answers: FromDishka[IdentityAnswerService],
        potential_session: FromDishka[RedisPotentialSession],
    ) -> None:
        contact_id = await _opened_contact(potential_session, cb)
        if contact_id is None:
            callback_answer.text = tpl.ConfrontationTemplates.toast_already_answered()
            return
        assert cb.from_user is not None
        await identity_answers.link(
            contact_id=contact_id,
            other_contact_id=callback_data.cid,
            created_by=cb.from_user.id,
        )
        await _strip(cb)
        callback_answer.text = tpl.ConfrontationTemplates.toast_linked()

    @router.callback_query(IdentityAnswerCb.filter(F.act == "none"))
    @flags.callback_answer(pre=False)
    @inject
    async def on_no_match(
        cb: CallbackQuery,
        callback_answer: CallbackAnswer,
        identity_answers: FromDishka[IdentityAnswerService],
        potential_session: FromDishka[RedisPotentialSession],
    ) -> None:
        contact_id = await _opened_contact(potential_session, cb)
        if contact_id is None:
            callback_answer.text = tpl.ConfrontationTemplates.toast_already_answered()
            return
        assert cb.from_user is not None
        closed = await identity_answers.refute_all_open(
            contact_id=contact_id, created_by=cb.from_user.id
        )
        await _strip(cb)
        callback_answer.text = (
            tpl.ConfrontationTemplates.toast_refuted()
            if closed
            else tpl.ConfrontationTemplates.toast_already_answered()
        )

    return router


async def _opened_contact(
    session: RedisPotentialSession, cb: CallbackQuery
) -> int | None:
    """Whose card is open — read from the SESSION, never from FSM data
    (`handlers-potential.md` §35: every compound flow's `state.clear()` wipes
    FSM, and the confrontation can outlive several of them)."""
    assert cb.from_user is not None
    ui = await session.get_ui_state(cb.from_user.id)
    opened = ui.get("opened_contact_id")
    return int(opened) if opened else None


async def _strip(cb: CallbackQuery) -> None:
    """Drop the keyboard so the answered question cannot be answered twice."""
    if cb.message is None or cb.bot is None:
        return
    with contextlib.suppress(*_STRIP_ERRORS):
        await cb.bot.edit_message_reply_markup(
            chat_id=cb.message.chat.id,
            message_id=cb.message.message_id,
            reply_markup=None,
        )
