"""Inbox item handlers (f7 §4.9-4/5) — the two blue buttons under an unread
partner-message item.

Mark-read deletes the item message and writes the per-item seen event
(Clarify 1: the classic watermark when the item is the OLDEST unread — the
watermark advances and rows stay small; `seen_event_ids` otherwise). Reply
deletes the OTHER item messages, stashes the reply seed (the doctor-topic
quote anchor + the answered group), and enters the producer dialog — the
confirmed answer travels through `deliver_to_doctor`.
"""

from __future__ import annotations

import contextlib

import structlog
from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InaccessibleMessage
from dishka.integrations.aiogram import FromDishka, inject

from apps.potential.features.potential_pipeline.render.inbox_items import (
    build_inbox_items,
)
from apps.potential.models.enums import EventType
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.protocols import EventWriter
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)


class InboxCb(CallbackData, prefix="ibx"):
    """An inbox item button: act 'r' = reply · 'k' = mark-read; sec 'd' =
    doctor · 'a' = analyses. Worst packed case `ibx:r:123456789:d` — well
    inside the 64-byte budget (handlers.md §15; `ibx` grep-verified unique)."""

    act: str
    gk: int  # the item's group_key
    sec: str


def _section(code: str) -> str:
    return "doctor" if code == "d" else "analyses"


async def _seen_payload_for(
    fetcher: CardFetcher, *, contact_id: int, telegram_id: int, gk: int, section: str
) -> dict[str, object] | None:
    """Clarify 1: watermark when the item is the OLDEST unread, per-item ids
    otherwise. None = the item is not unread any more (already handled)."""
    card = await fetcher.fetch_card(contact_id=contact_id, telegram_id=telegram_id)
    items = build_inbox_items(card.events, section=section)
    target = next((i for i in items if i.group_key == gk), None)
    if target is None:
        return None
    oldest = min(min(i.event_ids) for i in items)
    if oldest in target.event_ids:
        return {"section": section, "up_to_event_id": max(target.event_ids)}
    return {"section": section, "seen_event_ids": list(target.event_ids)}


def create_inbox_router() -> Router:
    """Build the inbox-item router (name='track_b_inbox')."""
    router = Router(name="track_b_inbox")

    @router.callback_query(InboxCb.filter(F.act == "k"))
    @inject
    async def on_inbox_read(
        cb: CallbackQuery,
        callback_data: InboxCb,
        session: FromDishka[RedisPotentialSession],
        card_fetcher: FromDishka[CardFetcher],
        events: FromDishka[EventWriter],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert cb.message is not None
        assert not isinstance(cb.message, InaccessibleMessage)
        telegram_id = cb.from_user.id
        ui_state = await session.get_ui_state(telegram_id)
        contact_id = ui_state.get("opened_contact_id")
        if contact_id is None:
            logger.warning("inbox_read_no_contact", telegram_id=telegram_id)
            return
        section = _section(callback_data.sec)
        payload = await _seen_payload_for(
            card_fetcher,
            contact_id=int(contact_id),
            telegram_id=telegram_id,
            gk=callback_data.gk,
            section=section,
        )
        if payload is not None:
            await events.append(
                contact_id=int(contact_id),
                event_type=EventType.PARTNER_MESSAGES_SEEN,
                payload=payload,
                created_by=telegram_id,
            )
        with contextlib.suppress(TelegramBadRequest):
            await cb.bot.delete_message(
                chat_id=cb.message.chat.id, message_id=cb.message.message_id
            )
        logger.info(
            "inbox_item_marked_read",
            manager_id=telegram_id,
            contact_id=contact_id,
            group_key=callback_data.gk,
            section=section,
        )

    @router.callback_query(InboxCb.filter(F.act == "r"))
    @inject
    async def on_inbox_reply(
        cb: CallbackQuery,
        callback_data: InboxCb,
        state: FSMContext,
        session: FromDishka[RedisPotentialSession],
        card_fetcher: FromDishka[CardFetcher],
        process_manager: FromDishka[NormalizerProcessManager],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert cb.message is not None
        assert not isinstance(cb.message, InaccessibleMessage)
        telegram_id = cb.from_user.id
        ui_state = await session.get_ui_state(telegram_id)
        contact_id = ui_state.get("opened_contact_id")
        if contact_id is None:
            logger.warning("inbox_reply_no_contact", telegram_id=telegram_id)
            return
        section = _section(callback_data.sec)
        card = await card_fetcher.fetch_card(
            contact_id=int(contact_id), telegram_id=telegram_id
        )
        items = build_inbox_items(card.events, section=section)
        target = next(
            (i for i in items if i.group_key == callback_data.gk), None
        )
        # the answered item's doctor-topic message id = the native-quote anchor
        anchor: int | None = None
        question = ""
        if target is not None:
            question = target.text
            for ev in card.events:
                if ev.id in target.event_ids:
                    raw = ev.payload.get("topic_message_id")
                    anchor = int(raw) if raw is not None else None
                    break
        # hide EVERY item message (this one + the siblings, §4.9-4) — the
        # dialog screen replaces the inbox view.
        data = await state.get_data()
        item_ids = {int(i) for i in data.get("inbox_item_msg_ids", [])}
        item_ids.add(cb.message.message_id)
        for mid in item_ids:
            with contextlib.suppress(TelegramBadRequest):
                await cb.bot.delete_message(
                    chat_id=cb.message.chat.id, message_id=mid
                )
        from apps.potential.features.potential_pipeline.handlers.track_b.producer_dialog import (  # noqa: E501
            enter_producer_dialog,
        )

        await enter_producer_dialog(
            cb,
            state,
            int(contact_id),
            card=card,
            bot=cb.bot,
            manager=process_manager,
            reply_to_message_id=anchor,
            answering_group_key=callback_data.gk,
            seed_question=question,
        )
        logger.info(
            "inbox_item_reply_started",
            manager_id=telegram_id,
            contact_id=contact_id,
            group_key=callback_data.gk,
            section=section,
        )

    return router
