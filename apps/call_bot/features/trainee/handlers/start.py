"""/start — drain legacy + batch-delete tracked msgs + install fresh main (S5c).

Pre-flight steps:
1. drain_legacy_keyboard_anchor (one-shot S5b → S5c migration). If the legacy
   field was set, also send a one-shot ReplyKeyboardRemove to wipe the
   persistent reply-keyboard residue (PM-S5c-3).
2. batch-delete every previously-tracked bot message via bot.delete_messages
   in chunks of 100 (Bot API ≥ 6.7).
3. clear_cleanup_msg_ids in Redis.

Then re-render-or-build: a present Redis batch (even an empty "all closed"
list) is re-rendered as-is from Redis (no DB); only an absent batch (first
/start ever, or post-reset) triggers load_batch → install_main.

Role fork: an OWNER /start does NOT run the trainee dialing flow — it sends and
pins the ❓ assistant Home, sets the QA question state, and returns early (MCP1,
§11.4).
"""

from __future__ import annotations

import structlog
from aiogram import Bot, Router
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    Message,
    ReplyKeyboardRemove,
)
from dishka.integrations.aiogram import FromDishka, inject

from apps.call_bot.errors import BatchExhaustedError
from apps.call_bot.features.trainee.gate_recompute import fire_and_forget_recompute
from apps.call_bot.features.trainee.render_batch import (
    build_batch_content,
    empty_batch_content,
)
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.batch_service import BatchService
from apps.call_bot.services.lock_sweep import make_obzvon_rerender
from apps.call_bot.services.main_message_service import MainMessageService
from apps.call_bot.services.protocols import BatchFetcher, QATabHandler
from apps.qa.features.qa_assistant.states import QASg
from libs.core.config import Settings
from libs.core.i18n import _t, current_lang
from libs.llm.engine.claude_runner import cancel_pending
from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from libs.repositories.protocols import ObzvonGateReader
from libs.telegram.delete_messages import delete_messages_chunked

logger = structlog.get_logger(__name__)


async def handle_cmd_start(  # noqa: C901, PLR0913, PLR0915
    *,
    bot: Bot,
    telegram_id: int,
    start_msg_id: int,
    trainee_session: RedisTraineeSession,
    call_state: RedisCallState,
    batch_service: BatchFetcher,
    main_msg: MainMessageService,
    settings: Settings,
    gate: ObzvonGateReader,
    state: FSMContext,
    role: ManagerRole = ManagerRole.TRAINEE,
    qa_handler: QATabHandler | None = None,
) -> None:
    """Extracted for direct test invocation (no Dishka @inject)."""
    # /start is a hard reset of the tab UI. Free any stranded Claude lock first:
    # cancel the in-flight runner (its send() finally reaps the OS process) and
    # reset the shared per-user FSM — clears any waiting_response /
    # waiting_normalizing busy flag + the normalizer's FSM-stored history.
    # Process-per-question means there is no long-lived process to stop, so
    # cancelling the one runner task is the whole job (design §4.1; QA Redis
    # history is cleared at the next QA tab entry — avoids a cross-project import).
    cancel_pending(telegram_id)
    await state.set_state(None)

    # Delete the PREVIOUS /start user message (single id stored in Redis —
    # overwritten each /start, so no accumulation). Then save THIS /start id
    # for the next cycle. Bot can delete user messages in private chats
    # within 48h (Bot API). Older messages → suppress the error.
    prev_start = await trainee_session.get_last_start_msg_id(telegram_id)
    if prev_start is not None:
        try:
            await bot.delete_message(telegram_id, prev_start)
        except (TelegramBadRequest, TelegramNotFound) as e:
            logger.debug(
                "prev_start_delete_suppressed",
                telegram_id=telegram_id,
                msg_id=prev_start,
                error=str(e),
            )
    await trainee_session.save_last_start_msg_id(telegram_id, start_msg_id)

    # Drain legacy anchor FIRST but act on it last — the wipe-keyboard message
    # we send below must not be erased by the batch-delete of the same cycle.
    legacy_anchor = await trainee_session.drain_legacy_keyboard_anchor(telegram_id)

    cleanup_ids = await trainee_session.get_cleanup_msg_ids(telegram_id)
    if cleanup_ids:
        await delete_messages_chunked(bot, telegram_id, cleanup_ids)
    await trainee_session.clear_cleanup_msg_ids(telegram_id)

    # PM-S5c-3: wipe S5b reply-keyboard AFTER cleanup so the wipe message
    # survives this /start and is removed by the NEXT /start.
    if legacy_anchor is not None:
        try:
            await bot.delete_message(telegram_id, legacy_anchor)
        except (TelegramBadRequest, TelegramNotFound) as e:
            logger.debug(
                "legacy_anchor_delete_suppressed",
                telegram_id=telegram_id,
                msg_id=legacy_anchor,
                error=str(e),
            )
        wipe = await bot.send_message(
            telegram_id,
            " ",
            reply_markup=ReplyKeyboardRemove(remove_keyboard=True),
        )
        await trainee_session.track_cleanup_msg_id(telegram_id, wipe.message_id)

    # /start NEVER touches the DB and NEVER mutates an existing list. The batch
    # is a stable set of ids in Redis; even called-without-итог ids stay.
    await trainee_session.save_current_contact_id(telegram_id, None)
    await trainee_session.save_adding_contact(telegram_id, False)
    # LangMiddleware has already resolved _lang_var for this update; storing it
    # lets a render made FOR him from ANOTHER manager's request speak HIS
    # language (a ContextVar would carry the other manager's).
    await trainee_session.save_lang(telegram_id, current_lang())

    # Owner surface (MCP1): a `role='owner'` row sees ONLY the ❓ assistant —
    # NO anchor tab row, NO obzvon/potential install (his lists are empty,
    # nothing to switch to). The qa Home becomes his resting main message. The
    # cleanup preamble above already ran (harmless), so old messages are drained.
    if role is ManagerRole.OWNER and qa_handler is not None:
        try:
            surface = await qa_handler.enter(telegram_id)
        except FileNotFoundError:
            # The cleanup preamble already deleted the owner's old messages, so a
            # failed enter() (e.g. missing transcript dir) must NOT leave a blank
            # screen (logging.md §5). Reply a bilingual fallback + log to the topic.
            logger.exception("owner_start_enter_failed", telegram_id=telegram_id)
            await bot.send_message(
                telegram_id,
                _t(
                    ru="⚠️ Не удалось открыть помощника. Отправьте /start ещё раз.",
                    uz="⚠️ Yordamchini ochib bo'lmadi. Yana /start yuboring.",
                ),
            )
            return
        main = await bot.send_message(
            telegram_id,
            surface.text,
            reply_markup=surface.keyboard,
            parse_mode="HTML",
        )
        await trainee_session.save_main_msg_id(telegram_id, main.message_id)
        await trainee_session.save_active_tab(telegram_id, "qa")
        await trainee_session.track_cleanup_msg_id(telegram_id, main.message_id)
        # Pin the Home so it stays at the top while the chat fills with Q&A (§11.4).
        # The next /start deletes the old Home (clearing its pin) then pins the
        # fresh one. A pin failure (not enough rights / already pinned) must never
        # blank the surface — suppress and continue.
        try:
            await bot.pin_chat_message(
                chat_id=telegram_id,
                message_id=main.message_id,
                disable_notification=True,
            )
            logger.info(
                "owner_home_pinned",
                telegram_id=telegram_id,
                main_msg_id=main.message_id,
            )
        except (TelegramBadRequest, TelegramNotFound) as e:
            logger.debug("owner_home_pin_failed", telegram_id=telegram_id, error=str(e))
        # The owner lands on ❓ directly (never via a tab switch), so set the
        # assistant's input state here — otherwise the global content filter sees
        # state=None and blocks every message he types (a manager gets this in
        # handle_tab_switch via `entering_qa`).
        await state.set_state(QASg.waiting_question)
        logger.info(
            "owner_started", telegram_id=telegram_id, main_msg_id=main.message_id
        )
        return

    # Obzvon discipline gate (Feature 2): read the cached lock flag so the list
    # renders red when the trainee's potential roster is dirty, then self-heal
    # the flag in the background (so a fix in Потенциальные unlocks on next /start).
    # The rerender closure repaints the list the instant the flag flips (Part B).
    locked = await gate.is_obzvon_locked(telegram_id)
    rerender = make_obzvon_rerender(
        bot=bot, session=trainee_session, call_state=call_state, settings=settings
    )

    batch = await trainee_session.get_batch(telegram_id)
    if batch is not None:
        # Batch field present (even an empty list = "all closed" screen) -> just
        # re-render from Redis.
        states = await call_state.get_batch_states(telegram_id, batch)
        fresh = await trainee_session.get_batch_ad_fresh(telegram_id)
        text, kb = build_batch_content(
            batch,
            states,
            webapp_url=settings.call.webapp_url,
            fresh_ad_ids=frozenset(fresh),
            locked=locked,
        )
        anchor_id, main_id = await main_msg.install_main(
            telegram_id,
            content_text=text,
            content_kb=kb,
        )
        fire_and_forget_recompute(gate, telegram_id, rerender)
        logger.info(
            "trainee_started",
            telegram_id=telegram_id,
            anchor_msg_id=anchor_id,
            main_msg_id=main_id,
            batch_size=len(batch),
            rebuilt=False,
        )
        return

    # No batch in Redis (first /start ever, or after a hard reset) -> build one.
    last_id = await trainee_session.get_last_contact_id(telegram_id)
    try:
        result = await batch_service.load_batch(telegram_id, last_id)
    except BatchExhaustedError:
        text, kb = empty_batch_content(locked=locked)
        await main_msg.install_main(
            telegram_id,
            content_text=text,
            content_kb=kb,
        )
        fire_and_forget_recompute(gate, telegram_id, rerender)
        logger.info("trainee_started_empty", telegram_id=telegram_id)
        return

    batch, fresh_ids = await BatchService.persist_batch_result(
        trainee_session, telegram_id, result
    )
    states = await call_state.get_batch_states(telegram_id, batch)
    text, kb = build_batch_content(
        batch,
        states,
        webapp_url=settings.call.webapp_url,
        fresh_ad_ids=fresh_ids,
        locked=locked,
    )
    anchor_id, main_id = await main_msg.install_main(
        telegram_id,
        content_text=text,
        content_kb=kb,
    )
    fire_and_forget_recompute(gate, telegram_id, rerender)
    logger.info(
        "trainee_started",
        telegram_id=telegram_id,
        anchor_msg_id=anchor_id,
        main_msg_id=main_id,
        batch_size=len(batch),
        rebuilt=True,
    )


def create_start_router() -> Router:
    """Create /start handler router."""
    router = Router(name="trainee_start")

    @router.message(CommandStart())
    @inject
    async def cmd_start(  # noqa: PLR0913
        message: Message,
        state: FSMContext,
        trainee_session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        batch_service: FromDishka[BatchFetcher],
        main_msg: FromDishka[MainMessageService],
        settings: FromDishka[Settings],
        gate: FromDishka[ObzvonGateReader],
        qa_handler: FromDishka[QATabHandler],
        trainee: Manager,
    ) -> None:
        assert message.from_user is not None
        assert message.bot is not None
        await handle_cmd_start(
            bot=message.bot,
            telegram_id=message.from_user.id,
            start_msg_id=message.message_id,
            trainee_session=trainee_session,
            call_state=call_state,
            batch_service=batch_service,
            main_msg=main_msg,
            settings=settings,
            gate=gate,
            state=state,
            role=trainee.role,
            qa_handler=qa_handler,
        )

    return router
