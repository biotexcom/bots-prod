"""[✅ Попала в программу] click handler -- Phase S6 Phase 6 (Ветка A).

Single-shot terminal write. Reads `contact_id` directly from `FinalSub.
callback_data` (PM-S6-0b: never relies on FSM after a SAVE flow that may
have called `state.clear()`).

Flow:
  1. Fetch the card (we need `card.finale_preconditions.previous_*_event_id`
     to write into the event payload).
  2. Call `FinaleService.mark_joined_program(...)` -- transactional
     event INSERT + `contacts.status='in_program'` + `in_program_at=now()`.
  3. On `FinalePreconditionsNotMet` (stale keyboard / DB unique violation)
     -> bilingual toast `popup_finale_already_done()`. Re-render swallowed
     here on purpose -- the trainee will see fresh state on the next click.
  4. On `FinaleWriteError` (infra) -> bilingual toast
     `popup_save_failed_retry()`. Logged with `logger.exception(...)` so
     `TelegramErrorHandler` forwards to the error topic.
  5. On success: re-fetch the card (now Mode 4 = IN_PROGRAM) and AWAIT
     `render_main_card` -- terminal renders MUST be sequential, fire-and-forget
     would interleave with potential `hide_if_empty` follow-up (Phase 10
     scope; Phase 6 just renders Mode 4).

Decorator order per `handlers.md` §12 + §32:
    @router.callback_query(FinalSub.filter(F.action == FinalSubAction.JOINED))
    @flags.callback_answer(pre=False)
    @inject
    async def on_joined(...):

`except* ContactNotFoundError` covers the TaskGroup-wrapped raise from
`card_fetcher.fetch_card` per `handlers.md` §32.
"""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router, flags
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ContactNotFoundError
from libs.config import Settings
from potential.errors import FinalePreconditionsNotMet, FinaleWriteError
from potential.features.potential_pipeline.callbacks import (
    FinalSub,
    FinalSubAction,
)
from potential.features.potential_pipeline.render.main_card import render_main_card
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.services.protocols import CardFetcher, ProgramJoinedMarker

logger = structlog.get_logger(__name__)


async def handle_finale_joined(
    cb: CallbackQuery,
    callback_data: FinalSub,
    callback_answer: CallbackAnswer,
    state: FSMContext,
    *,
    service: ProgramJoinedMarker,
    card_fetcher: CardFetcher,
    bot: Bot,
    settings: Settings,
) -> None:
    """Joined-program click — module-level so unit tests can call directly.

    Doesn't rely on Dishka container; tests pass AsyncMocks for `service` /
    `card_fetcher` and a MagicMock-ish `bot`.
    """
    assert cb.from_user is not None
    assert cb.message is not None
    telegram_id = cb.from_user.id
    contact_id = callback_data.contact_id
    msg_id = cb.message.message_id

    # PM-S3-4: clear FSM at the top of every SAVE handler. Idempotent retries
    # of the same click should not see stale state. The contact_id we need
    # comes from CallbackData (PM-S6-0b), not FSM.
    await state.clear()

    # Step 1 — fetch the card so we can extract `finale_preconditions` event
    # ids. TaskGroup-wrapped raise of `ContactNotFoundError` per handlers.md
    # §32 needs `except*` (we cannot `return` inside `except*`, so use a
    # local flag + early return after the try/except).
    contact_missing = False
    try:
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
    except* ContactNotFoundError:
        contact_missing = True
    if contact_missing:
        callback_answer.text = MainCardTemplates.popup_contact_not_found()
        logger.warning(
            "finale_joined_contact_not_found",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return

    pre = card.finale_preconditions
    if not pre.met:
        # Pre-server-side guard: the dispatcher should have blocked this, but
        # defend against a stale-keyboard click after the dispatcher rendered.
        callback_answer.text = MainCardTemplates.popup_finale_preconditions_not_met()
        logger.info(
            "finale_joined_blocked_by_preconditions",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return

    # `met=True` invariant: both ids non-None (see `FinalePreconditions`
    # docstring). Assert for tighten-types — the service signature requires
    # `int`, not `int | None`, so the type narrow must be explicit.
    assert pre.previous_coke_event_id is not None
    assert pre.previous_analysis_event_id is not None

    # Step 2 — transactional write.
    try:
        await service.mark_joined_program(
            contact_id=contact_id,
            telegram_id=telegram_id,
            previous_coke_event_id=pre.previous_coke_event_id,
            previous_analysis_event_id=pre.previous_analysis_event_id,
        )
    except FinalePreconditionsNotMet:
        # Stale keyboard or already-finalized: surface bilingual toast.
        # `logger.info` (NOT exception) — this is user-error, no traceback.
        callback_answer.text = MainCardTemplates.popup_finale_already_done()
        logger.info(
            "finale_joined_blocked_by_stale_keyboard",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return
    except FinaleWriteError:
        # Infra failure inside the txn body — service translated and rolled
        # back. Surface retry toast + log with traceback so
        # `TelegramErrorHandler` forwards to the error topic.
        callback_answer.text = MainCardTemplates.popup_save_failed_retry()
        logger.exception(
            "finale_joined_write_error",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return

    # Step 3 — re-fetch + AWAIT terminal render. Mode 4 (IN_PROGRAM) is final;
    # we want the trainee to see it before any follow-up runs.
    card_after = await card_fetcher.fetch_card(
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
    await render_main_card(
        bot,
        telegram_id,
        card_after,
        msg_id=msg_id,
        webapp_url=settings.call.webapp_url or "",
    )
    logger.info(
        "finale_joined_rendered",
        telegram_id=telegram_id,
        contact_id=contact_id,
        mode=card_after.mode.value,
    )


def create_finale_joined_router() -> Router:
    """Router with a single callback handler on `FinalSub(action=JOINED)`."""
    router = Router(name="potential_pipeline_finale_joined")

    @router.callback_query(FinalSub.filter(F.action == FinalSubAction.JOINED))
    @flags.callback_answer(pre=False)
    @inject
    async def on_joined(
        cb: CallbackQuery,
        callback_data: FinalSub,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        service: FromDishka[ProgramJoinedMarker],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        await handle_finale_joined(
            cb,
            callback_data,
            callback_answer,
            state,
            service=service,
            card_fetcher=card_fetcher,
            bot=bot,
            settings=settings,
        )

    return router


__all__ = ["create_finale_joined_router", "handle_finale_joined"]
