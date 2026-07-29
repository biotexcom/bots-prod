"""The thread's life on screen (fix-2 §4.5) — post, repost, read, reply.

ONE living message per (manager, girl, performer). Opening her card draws it
FRESH — delete the old copy, send a new one at the bottom, persist the anchor —
which is the cure for ledger 9's four accumulated copies. A counterpart reply
while her card is open reposts it to the bottom with full history, DEBOUNCED so
a five-message lab burst produces one repost, not five (grill §5.7). A reply
while the manager is elsewhere only lights the badges; the thread waits under
her card.

[Прочитано] closes the round: append `CONVERSATION_READ`, delete the message,
kill its link tokens, clear the anchor. The NEXT message starts a fresh thread.
[Ответить] enters the producer dialog bound to that conversation, exactly as
the inbox reply did.
"""

from __future__ import annotations

import asyncio
import contextlib
from typing import TYPE_CHECKING

import structlog
from aiogram import F, Router
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InaccessibleMessage
from dishka.integrations.aiogram import FromDishka, inject

from apps.potential.features.potential_pipeline.render.thread_message import (
    ThreadCb,
    build_thread_view,
    fallback_name_for,
    role_label_for,
)
from apps.potential.features.potential_pipeline.templates.thread_templates import (
    ThreadTemplates,
)
from apps.potential.models.enums import EventType
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.protocols import EventReader, EventWriter
from apps.potential.repositories.redis_potential_session import (
    RedisPotentialSession,
)
from apps.potential.services.protocols import CardFetcher
from apps.potential.services.track_state.conversation_state import (
    ConversationPerformer,
    compute_conversation_state,
)
from libs.files.link_tokens import LinkTokenService

if TYPE_CHECKING:
    from aiogram import Bot

    from apps.potential.models.candidate_event import CandidateEvent
    from apps.potential.models.card_data import PotentialCardData

logger = structlog.get_logger(__name__)

_TG_ERRORS = (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError)

# C23: inside the lab's own burst cadence and far under a human's notice. A
# burst RE-ARMS the timer, so five replies in three seconds are one repost.
THREAD_REPOST_DEBOUNCE_S = 3.0

# Process-local timers (architecture.md: single process is LOCKED, main.md) —
# a strong reference set so a pending repost is never GC'd mid-flight.
_repost_timers: dict[tuple[int, int, str], asyncio.Task[None]] = {}


def conversation_key(tid: int, contact_id: int, performer: str) -> str:
    """The link-token bucket for one conversation (C15/C16)."""
    girl = str(contact_id) if contact_id else "general"
    return f"{tid}:{girl}:{performer}"


def _on_timer_done(key: tuple[int, int, str], task: asyncio.Task[None]) -> None:
    _repost_timers.pop(key, None)
    if task.cancelled():
        return
    if (exc := task.exception()) is not None:
        logger.error("thread_repost_failed", error=str(exc))


async def post_thread_fresh(  # noqa: PLR0913 — one send, everything it needs
    bot: Bot,
    session: RedisPotentialSession,
    links: LinkTokenService,
    *,
    telegram_id: int,
    contact_id: int,
    events: list[CandidateEvent],
    performer: ConversationPerformer,
    domain: str,
    header_name: str | None = None,
) -> int | None:
    """Draw this performer's thread fresh — exactly ONE copy on screen.

    The `repost.py::_delete_then_send_persist` shape with a thread anchor
    instead of `main_msg_id`: delete the old copy (failures are non-fatal, it
    may already be gone), send the new one at the bottom, persist the anchor and
    push the id to the /start cleanup list so it drains like everything else.
    Returns the new message id, or None when the round is empty.

    Takes the girl's id + her events rather than a whole card: change 17's
    notifier runs at APP scope, where the REQUEST-scoped card service cannot be
    resolved — and the fold is all this ever read out of the card.
    """
    conversation = compute_conversation_state(events).for_performer(performer)
    old = await session.get_thread_msg_id(telegram_id, contact_id, performer.value)
    if not conversation.items:
        # Nothing to show — make sure a stale copy does not linger.
        if old is not None:
            await _drop_message(bot, telegram_id, old)
            await session.clear_thread_msg_id(
                telegram_id, contact_id, performer.value
            )
        return None
    view = await build_thread_view(
        conversation,
        performer=performer,
        header_name=header_name or fallback_name_for(performer),
        role_label=role_label_for(performer),
        links=links,
        conversation_key=conversation_key(telegram_id, contact_id, performer.value),
        contact_id=contact_id,
        domain=domain,
    )
    if old is not None:
        await _drop_message(bot, telegram_id, old)
    sent = await bot.send_message(
        chat_id=telegram_id,
        text=view.text,
        reply_markup=view.keyboard,
        parse_mode="HTML",
    )
    await session.save_thread_msg_id(
        telegram_id, contact_id, performer.value, sent.message_id
    )
    await session.track_cleanup_msg_id(telegram_id, sent.message_id)
    logger.info(
        "thread_reposted",
        manager_id=telegram_id,
        contact_id=contact_id,
        performer=performer.value,
        lines=len(conversation.items),
    )
    return sent.message_id


async def _drop_message(bot: Bot, chat_id: int, msg_id: int) -> None:
    with contextlib.suppress(*_TG_ERRORS):
        await bot.delete_message(chat_id=chat_id, message_id=msg_id)


def schedule_thread_repost(
    coro_factory: object,
    *,
    telegram_id: int,
    contact_id: int,
    performer: str,
) -> None:
    """Arm (or re-arm) the debounced repost for one conversation.

    A burst of replies within `THREAD_REPOST_DEBOUNCE_S` collapses into ONE
    repost: each new call cancels the pending timer and starts a fresh one.
    """
    key = (telegram_id, contact_id, performer)
    if (pending := _repost_timers.get(key)) is not None:
        pending.cancel()

    async def _wait_then_post() -> None:
        await asyncio.sleep(THREAD_REPOST_DEBOUNCE_S)
        await coro_factory()  # type: ignore[operator]

    task = asyncio.create_task(
        _wait_then_post(), name=f"thread-repost-{telegram_id}-{contact_id}-{performer}"
    )
    _repost_timers[key] = task
    task.add_done_callback(lambda t: _on_timer_done(key, t))


async def drain_thread_reposts() -> None:
    """Await every armed repost — the tests' deterministic flush."""
    while pending := [t for t in _repost_timers.values() if not t.done()]:
        await asyncio.gather(*pending, return_exceptions=True)


def create_thread_router() -> Router:
    """The thread's two buttons."""
    router = Router(name="pot_thread")

    @router.callback_query(ThreadCb.filter(F.act == "k"))
    @inject
    async def on_thread_read(
        cb: CallbackQuery,
        callback_data: ThreadCb,
        session: FromDishka[RedisPotentialSession],
        events: FromDishka[EventWriter],
        reader: FromDishka[EventReader],
        links: FromDishka[LinkTokenService],
    ) -> None:
        """[Прочитано] — the round is CLOSED; the next message starts fresh."""
        assert cb.from_user is not None
        assert cb.bot is not None
        if isinstance(cb.message, InaccessibleMessage) or cb.message is None:
            return
        tid = cb.from_user.id
        performer = ConversationPerformer(callback_data.perf)
        card_events = await reader.get_for_contact(callback_data.cid)
        conversation = compute_conversation_state(card_events).for_performer(
            performer
        )
        up_to = max((i.event_id for i in conversation.items), default=0)
        await events.append(
            contact_id=callback_data.cid,
            event_type=EventType.CONVERSATION_READ,
            payload={"performer": performer.value, "up_to_event_id": up_to},
            created_by=tid,
        )
        await links.kill_conversation(
            conversation_key(tid, callback_data.cid, performer.value)
        )
        await _drop_message(cb.bot, tid, cb.message.message_id)
        await session.clear_thread_msg_id(tid, callback_data.cid, performer.value)
        with contextlib.suppress(TelegramBadRequest):
            await cb.answer(text=ThreadTemplates.read_toast())
        logger.info(
            "conversation_read",
            manager_id=tid,
            contact_id=callback_data.cid,
            performer=performer.value,
            up_to_event_id=up_to,
        )

    @router.callback_query(ThreadCb.filter(F.act == "r"))
    @inject
    async def on_thread_reply(
        cb: CallbackQuery,
        callback_data: ThreadCb,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        process_manager: FromDishka[NormalizerProcessManager],
    ) -> None:
        """[Ответить] — bind the manager's next text to this conversation.

        The thread message STAYS on screen: it reposts on the next incoming
        reply. The anchor is the newest incoming item's `topic_message_id`, the
        same native-quote anchor the inbox reply used.
        """
        assert cb.from_user is not None
        assert cb.bot is not None
        if isinstance(cb.message, InaccessibleMessage) or cb.message is None:
            return
        tid = cb.from_user.id
        performer = ConversationPerformer(callback_data.perf)
        card = await card_fetcher.fetch_card(
            contact_id=callback_data.cid, telegram_id=tid
        )
        anchor = _reply_anchor(card, performer)
        from apps.potential.features.potential_pipeline.handlers.track_b.producer_dialog import (  # noqa: E501
            enter_producer_dialog,
        )

        await enter_producer_dialog(
            cb,
            state,
            callback_data.cid,
            card=card,
            bot=cb.bot,
            manager=process_manager,
            reply_to_message_id=anchor,
        )
        logger.info(
            "thread_reply_opened",
            manager_id=tid,
            contact_id=callback_data.cid,
            performer=performer.value,
        )

    return router


def _reply_anchor(
    card: PotentialCardData, performer: ConversationPerformer
) -> int | None:
    """The newest incoming message of this round, as a native-quote anchor."""
    conversation = compute_conversation_state(card.events).for_performer(performer)
    incoming = [i.event_id for i in conversation.items if i.incoming]
    if not incoming:
        return None
    newest = max(incoming)
    for ev in card.events:
        if ev.id == newest:
            raw = ev.payload.get("topic_message_id")
            return int(raw) if raw is not None else None
    return None
