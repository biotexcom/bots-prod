"""[✅ Попала в программу] click handler -- Phase S6 Phase 6 + S14 Task 5.3.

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
  5. On success (S14 Task 5.3): contact disappears from the active list
     (filter excludes `status='in_program'`), so the Mode 4 banner
     re-render is gone. We fetch the saved-page list and fire a list
     render + bilingual toast `popup_joined_program_recorded()`.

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
from potential.features.potential_pipeline.render.list_view import (
    fire_and_forget_list_render,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import (
    CardFetcher,
    ListPageFetcher,
    ProgramJoinedMarker,
)
from potential.services.track_state.filter_migration import parse_filter_or_default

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
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
) -> None:
    """Joined-program click — module-level so unit tests can call directly.

    Doesn't rely on Dishka container; tests pass AsyncMocks for `service` /
    `card_fetcher` / `session` / `list_fetcher` and a MagicMock-ish `bot`.
    """
    _ = settings  # Mode 4 banner deletion (Task 5.3) removed the only use.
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

    # Step 3 (S14 Task 5.3) — navigate to the saved-page list. The contact
    # filters out via `status='in_program'`, so the manager sees the next
    # active candidate. Bilingual success popup confirms the write.
    ui = await session.get_ui_state(telegram_id)
    page = ui["page"] or 1
    filter_key = ui["filter"]
    active_filter = parse_filter_or_default(filter_key)
    page_data = await list_fetcher.fetch_page(
        telegram_id,
        filter_=active_filter,
        page=page,
    )
    await session.save_ui_state(
        telegram_id,
        page=page_data.page,
        filter_key=filter_key,
        opened_contact_id=None,
    )
    fire_and_forget_list_render(
        bot,
        telegram_id,
        page_data,
        msg_id=msg_id,
    )
    callback_answer.text = MainCardTemplates.popup_joined_program_recorded()
    logger.info(
        "finale_joined_navigated_to_list",
        telegram_id=telegram_id,
        contact_id=contact_id,
        page=page_data.page,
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
        session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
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
            session=session,
            list_fetcher=list_fetcher,
        )

    return router


__all__ = ["create_finale_joined_router", "handle_finale_joined"]
