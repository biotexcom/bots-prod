"""Callback flow consumer for `PreconfirmTextInputFlow` (Phase S6 Phase 9).

Wires the `[↩️ В обзвон]` flow:

  Step 0  -- preconfirm: presents the optional history-last suggestion
            (newest cancellation event whose `reason_code` is in the
            callback-eligible set, see `history_suggestion.py`). Trainee
            picks `[✅ Использовать эту причину]` OR taps `[✏️ Своя причина]`
            (manual fallback). When no eligible event exists, step 0 is
            skipped and the flow lands directly on the manual text-input.
  Step 1+ -- inner `TextInputWithLLMFlow`: text → LLM normalize → confirm /
            edit / save.
  Final   -- `QueueReturner.return_to_queue(...)` writes the
            `CONTACT_RETURNED_TO_QUEUE` event + flips status (HOT/WARM from
            last `added_to_pipeline`) + resets `assigned_to/at` + sets
            `available_from = today + 30d` inside one transaction.
            AFTER the txn commits, `remove_contact_from_all_batches` strips
            the contact from every trainee's persisted Redis batch (best
            effort -- Redis errors do not abort the user-facing flow).
            Card edits into the "↩️ Вернули в обзвон" confirmation card
            with a single `[◀ К списку]` button.

Routing: dispatched from `card.py::handle_pot_card_action` via the
`enter_return_flow` function -- same pattern as `enter_archive_flow` (the
PreconfirmConfig uses `_NeverEntry` so the constructor never registers an
entry-by-filter handler that would race the broader `PotCard.filter()` on
the card router).

State management (handlers.md §38):
  * SAVE handlers call `state.clear()` BEFORE business logic (idempotent
    retries safe).
  * CANCEL handlers call `state.set_state(None)` to preserve FSM data so the
    re-render of the previous screen still has `contact_id`.

`reason_code` mapping per `callback-flow.md` §"Шаг 1 — выбор причины":
  * `history_last` -- picked the suggestion built from the latest eligible
    cancellation event; FSM-persisted `previous_event_id` references that
    event for analytics.
  * `manager_custom` -- went through the manual text-input flow.

NO PII in logs (Phase 0 logging contract): only event_id / contact_id /
telegram_id / reason_code are logged.
"""

from __future__ import annotations

from typing import Any, Final, Literal

import structlog
from aiogram import Bot, F, Router, flags
from aiogram.filters import Filter, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import FromDishka
from dishka.integrations.aiogram import inject
from redis.asyncio import Redis

from call_bot.errors import ContactNotFoundError
from libs.flows.preconfirm import (
    PreconfirmConfig,
    SugCb,
    Suggestion,
    _SugAction,
    build_suggestion_context,
    create_preconfirm_router,
)
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    build_save_context,
)
from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message
from potential.errors import CallbackAlreadyReturned, CallbackQueueWriteError
from potential.features.potential_pipeline.render.callback_confirm import (
    fire_and_forget_callback_confirm_render,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.templates.callback_flow import (
    CallbackFlowTemplates,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.services.batch_cleanup import remove_contact_from_all_batches
from potential.services.history_suggestion import build_history_suggestion
from potential.services.protocols import CardFetcher, QueueReturner

logger = structlog.get_logger(__name__)

# Mirrors `history_suggestion.py` -- kept in lockstep so the event we find
# here matches the one the suggestion was derived from. Renaming either set
# requires touching both files.
_ELIGIBLE_EVENT_TYPES: Final[frozenset[EventType]] = frozenset(
    {
        EventType.ACTION_CANCELLED,
        EventType.CONTACT_NOT_JOINED_PROGRAM,
    }
)
_CALLBACK_REASON_CODES: Final[frozenset[str]] = frozenset(
    {
        "no_show",
        "not_treated",
        "stopped_coke",
        "period_cancelled",
        "other_cancelled",
        "not_joined",
    }
)

_HISTORY_REASON_CODE: Final[str] = "history_last"
_MANUAL_REASON_CODE: Final[str] = "manager_custom"


class CallbackFlowSG(StatesGroup):
    """FSM states for the [↩️ В обзвон] flow.

    `step0_suggestions` is the preconfirm chooser; the four `waiting_*`
    states are inherited from the inner `TextInputWithLLMFlow` shape. Names
    match the libs/flows contract (`PreconfirmConfig.__post_init__` +
    `TextInputLLMConfig.__post_init__` validators).
    """

    step0_suggestions = State()
    waiting_input = State()
    waiting_confirm = State()
    waiting_manual = State()
    waiting_manual_confirm = State()


class _NeverEntry(Filter):
    """Entry happens via `enter_return_flow` from card.py, never via filter.

    Mirrors `archive_flow._NeverEntry` -- keeps the PreconfirmTextInputFlow
    constructor from registering an `_on_entry` that would race the broader
    `PotCard.filter()` on the card router (first-match-wins).
    """

    async def __call__(self, _event: CallbackQuery) -> bool:
        return False


# ---- prompt / confirm / suggestion builders (signature shape per libs/flows) ----


async def _suggestion_builder(
    telegram_id: int,
    entity_id: int,
    lang: str,
) -> list[Suggestion]:
    """Placeholder -- the real builder needs `card.events`, NOT in the
    libs/flows callback signature.

    `enter_return_flow` builds the (zero or one) suggestion UPFRONT and
    persists it via `state.update_data(suggestions=[...])` BEFORE the
    preconfirm router takes over, so this builder is never invoked by
    libs/flows. Returning an empty list keeps the contract honest if the FSM
    ever lands here through a misconfigured entry.
    """
    _ = telegram_id, entity_id, lang
    return []


async def _prompt_with_suggestions(
    telegram_id: int,
    entity_id: int,
    lang: str,
) -> str:
    """Step-0 prompt fallback. Real prompt is built by `enter_return_flow`."""
    _ = telegram_id, entity_id, lang
    return CallbackFlowTemplates.prompt_text(suggestion=None)


async def _text_prompt(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return CallbackFlowTemplates.text_prompt()


async def _text_confirm(
    telegram_id: int,
    entity_id: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang
    return CallbackFlowTemplates.text_confirm(original=original, normalized=normalized)


async def _text_manual(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return CallbackFlowTemplates.text_manual_prompt()


async def _text_llm_failed(
    telegram_id: int,
    entity_id: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang, normalized
    return CallbackFlowTemplates.text_llm_failed(original=original)


# ---- enter_return_flow: dispatched from card.py -------------------------


def _find_eligible_event_id(
    history_events: list[CandidateEvent],
) -> int | None:
    """Return the id of the newest event matching `build_history_suggestion`.

    Mirrors the same iteration order + filtering rules so the previous_event_id
    persisted into FSM (and ultimately into the `contact_returned_to_queue`
    payload) references exactly the event whose text is shown to the trainee.
    """
    for ev in reversed(history_events):
        if ev.event_type not in _ELIGIBLE_EVENT_TYPES:
            continue
        reason_code = ev.payload.get("reason_code")
        if not isinstance(reason_code, str):
            continue
        if reason_code not in _CALLBACK_REASON_CODES:
            continue
        return ev.id
    return None


async def enter_return_flow(
    callback: CallbackQuery,
    state: FSMContext,
    contact_id: int,
    *,
    history_events: list[CandidateEvent],
    lang: str,
) -> None:
    """Set up the preconfirm step 0 directly from a pre-fetched card.

    Called by `handle_pot_card_action` for `CardAction.RETURN_TO_QUEUE` (any
    non-REJECTED mode). Builds the optional history suggestion UPFRONT (using
    `card.events` which the libs/flows suggestion-builder Callable can't
    see), persists it (and its `previous_event_id`) in FSM, and edits the
    main message into the chooser keyboard. When no eligible event exists,
    transitions directly to `waiting_input` so the trainee lands on the
    manual prompt without an empty step-0 chooser.
    """
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None
    _ = lang  # consumed by the templates via `_lang_var.get()`.

    suggestion = build_history_suggestion(history_events)
    previous_event_id: int | None = None
    if suggestion is not None:
        previous_event_id = _find_eligible_event_id(history_events)

    persisted: list[dict[str, Any]] = (
        [
            {
                "code": suggestion.code,
                "label": suggestion.label,
                "reason_ru": suggestion.reason_ru,
                "reason_uz": suggestion.reason_uz,
            },
        ]
        if suggestion is not None
        else []
    )
    thread_id = getattr(callback.message, "message_thread_id", None) or 0
    await state.update_data(
        contact_id=contact_id,
        entry_thread_id=thread_id,
        entry_msg_id=callback.message.message_id,
        source_lang=_lang_var.get(),
        suggestions=persisted,
        previous_event_id=previous_event_id,
    )

    if suggestion is None:
        # Skip step 0 entirely -- land on the inner waiting_input state with
        # the manual text prompt + cancel button.
        await state.set_state(CallbackFlowSG.waiting_input)
        text = CallbackFlowTemplates.text_prompt()
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=CallbackFlowTemplates.btn_cancel_label(),
                        callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                    ),
                ],
            ],
        )
    else:
        await state.set_state(CallbackFlowSG.step0_suggestions)
        text = CallbackFlowTemplates.prompt_text(suggestion=suggestion)
        kb = _build_step0_keyboard(suggestion)

    await edit_message(
        callback.bot,
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        text=text,
        reply_markup=kb,
    )
    logger.info(
        "callback_flow_entered",
        telegram_id=callback.from_user.id,
        contact_id=contact_id,
        has_suggestion=suggestion is not None,
        previous_event_id=previous_event_id,
    )


def _build_step0_keyboard(suggestion: Suggestion) -> InlineKeyboardMarkup:
    """Step-0 keyboard: history-pick + manual + cancel.

    Mirrors `libs/flows/preconfirm._kb` but uses the dedicated history button
    label (`btn_use_history_label`) so the verb stays `[✅ Использовать эту
    причину]` instead of `Suggestion.label` (which carries the reason text
    -- already shown above the keyboard in the prompt body).
    """
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text=CallbackFlowTemplates.btn_use_history_label(suggestion),
                callback_data=SugCb(action=_SugAction.PICK, idx=0).pack(),
            ),
        ],
        [
            InlineKeyboardButton(
                text=CallbackFlowTemplates.manual_button_label(),
                callback_data=SugCb(action=_SugAction.MANUAL).pack(),
            ),
        ],
        [
            InlineKeyboardButton(
                text=CallbackFlowTemplates.btn_cancel_label(),
                callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            ),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ---- consumer router: PICK / inner SAVE / CANCEL handlers ----------------


def create_callback_flow_router() -> Router:
    """FSM constructor (preconfirm + inner text_input) + consumer @inject handlers."""
    text_config = TextInputLLMConfig(
        states=CallbackFlowSG,
        entry_filter=_NeverEntry(),
        prompt_text=_text_prompt,
        confirm_text=_text_confirm,
        manual_prompt_text=_text_manual,
        llm_failed_text=_text_llm_failed,
        btn_save_label=CallbackFlowTemplates.btn_save(),
        btn_edit_label=CallbackFlowTemplates.btn_edit(),
        btn_cancel_label=CallbackFlowTemplates.btn_cancel_label(),
    )
    config = PreconfirmConfig(
        states=CallbackFlowSG,
        entry_filter=_NeverEntry(),
        prompt_text=_prompt_with_suggestions,
        suggestion_builder=_suggestion_builder,
        manual_button_label=CallbackFlowTemplates.manual_button_label(),
        btn_cancel_label=CallbackFlowTemplates.btn_cancel_label(),
        text_input=text_config,
    )
    parent = Router(name="callback_flow")
    parent.include_router(create_preconfirm_router(config))

    # ---- PICK on step-0 ------------------------------------------------

    @parent.callback_query(
        StateFilter(CallbackFlowSG.step0_suggestions),
        SugCb.filter(F.action == _SugAction.PICK),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_pick(
        cb: CallbackQuery,
        state: FSMContext,
        callback_data: SugCb,
        callback_answer: CallbackAnswer,
        queue_returner: FromDishka[QueueReturner],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        redis: FromDishka[Redis],
    ) -> None:
        result = await build_suggestion_context(cb, state, callback_data)
        if result is None:
            # Stale idx (kept keyboard across restart) -- toast + return.
            assert cb.from_user is not None
            logger.info(
                "callback_pick_stale_idx",
                telegram_id=cb.from_user.id,
                idx=callback_data.idx,
            )
            callback_answer.text = MainCardTemplates.popup_session_expired()
            return
        ctx, _suggestion = result
        # Pull previous_event_id BEFORE clearing FSM (ctx already snapshot'd
        # the rest of the flow data).
        data = await state.get_data()
        prev_raw = data.get("previous_event_id")
        previous_event_id: int | None = (
            int(prev_raw) if isinstance(prev_raw, int) else None
        )
        # PM-S3-4: clear FSM BEFORE business logic so an idempotent retry
        # (double tap that races) finds a clean slate.
        await state.clear()
        await _return_and_render(
            bot=bot,
            redis=redis,
            queue_returner=queue_returner,
            card_fetcher=card_fetcher,
            callback_answer=callback_answer,
            telegram_id=ctx.telegram_id,
            contact_id=ctx.entity_id,
            entry_msg_id=ctx.entry_msg_id,
            reason_code=_HISTORY_REASON_CODE,
            reason_ru=ctx.reason_ru,
            reason_uz=ctx.reason_uz,
            original_lang="uz" if ctx.original_lang == "uz" else "ru",
            normalized_by_llm=ctx.normalized_by_llm,
            previous_event_id=previous_event_id,
        )

    # ---- inner SAVE (text-input path) ----------------------------------

    @parent.callback_query(
        StateFilter(
            CallbackFlowSG.waiting_confirm,
            CallbackFlowSG.waiting_manual_confirm,
        ),
        FlowStepCb.filter(F.step == FlowStepAction.SAVE),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_save(
        cb: CallbackQuery,
        state: FSMContext,
        callback_answer: CallbackAnswer,
        queue_returner: FromDishka[QueueReturner],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        redis: FromDishka[Redis],
    ) -> None:
        ctx = await build_save_context(cb, state)
        # PM-S3-4: clear FSM BEFORE business logic.
        await state.clear()
        await _return_and_render(
            bot=bot,
            redis=redis,
            queue_returner=queue_returner,
            card_fetcher=card_fetcher,
            callback_answer=callback_answer,
            telegram_id=ctx.telegram_id,
            contact_id=ctx.entity_id,
            entry_msg_id=ctx.entry_msg_id,
            reason_code=_MANUAL_REASON_CODE,
            reason_ru=ctx.reason_ru,
            reason_uz=ctx.reason_uz,
            original_lang="uz" if ctx.original_lang == "uz" else "ru",
            normalized_by_llm=ctx.normalized_by_llm,
            previous_event_id=None,
        )

    # ---- CANCEL (step-0 + inner) ---------------------------------------

    @parent.callback_query(FlowStepCb.filter(F.step == FlowStepAction.CANCEL))
    @inject
    async def on_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        """Return to the previous main card without writing anything.

        PM-S4-3: `state.set_state(None)` preserves FSM data (contact_id /
        entry_msg_id) so the re-render below has what it needs.
        """
        assert cb.from_user is not None
        data = await state.get_data()
        telegram_id = cb.from_user.id
        contact_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        await state.set_state(None)
        if contact_id == 0 or entry_msg_id == 0:
            logger.warning(
                "callback_flow_cancel_missing_fsm_data",
                telegram_id=telegram_id,
            )
            return
        contact_missing = False
        try:
            card = await card_fetcher.fetch_card(
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
        except* ContactNotFoundError:
            contact_missing = True
        if contact_missing:
            logger.warning(
                "callback_cancel_contact_not_found",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
        )

    return parent


# ---- shared write + render helper ---------------------------------------


async def _return_and_render(
    *,
    bot: Bot,
    redis: Redis,
    queue_returner: QueueReturner,
    card_fetcher: CardFetcher,
    callback_answer: CallbackAnswer,
    telegram_id: int,
    contact_id: int,
    entry_msg_id: int,
    reason_code: str,
    reason_ru: str,
    reason_uz: str,
    original_lang: Literal["ru", "uz"],
    normalized_by_llm: bool,
    previous_event_id: int | None,
) -> None:
    """Run `return_to_queue` then re-fetch + render the confirmation card.

    On `CallbackQueueWriteError` we log + skip the confirmation render: the
    transaction rolled back, so the trainee's card state is unchanged.
    Re-rendering the original card would be redundant (no edit needed); the
    trainee sees the existing intermediate screen and can tap SAVE again.

    AFTER a successful txn, `remove_contact_from_all_batches` strips the
    contact id from every trainee's persisted Redis batch. Wrapped in the
    helper itself to swallow Redis errors -- failure must NOT corrupt the
    user-visible result (eventual consistency contract; stale ids self-heal
    on /start).

    `ContactNotFoundError` from the post-commit `fetch_card` is wrapped by
    `TaskGroup` inside `TraineeCardService.fetch_card`, hence `except*`.
    """
    eid: int | None = None
    try:
        eid = await queue_returner.return_to_queue(
            contact_id=contact_id,
            telegram_id=telegram_id,
            reason_code=reason_code,
            reason_ru=reason_ru,
            reason_uz=reason_uz,
            original_lang=original_lang,
            normalized_by_llm=normalized_by_llm,
            previous_event_id=previous_event_id,
        )
    except CallbackAlreadyReturned:
        # Stale-keyboard double-tap: terminal event already written.
        # Treat as success — re-render the card so trainee sees the result.
        logger.info(
            "callback_return_to_queue_already_returned",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        # Fall through to confirmation render; eid stays None (already-done path).
    except CallbackQueueWriteError:
        logger.exception(
            "callback_return_to_queue_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
            reason_code=reason_code,
        )
        callback_answer.text = MainCardTemplates.popup_save_failed_retry()
        return

    # Best-effort cross-trainee Redis cleanup -- swallowed inside the helper.
    await remove_contact_from_all_batches(redis, contact_id)

    contact_missing = False
    try:
        card_after = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
    except* ContactNotFoundError:
        contact_missing = True
    if contact_missing:
        logger.error(
            "callback_post_commit_contact_missing",
            telegram_id=telegram_id,
            contact_id=contact_id,
            event_id=eid,
        )
        return
    fire_and_forget_callback_confirm_render(
        bot,
        telegram_id,
        card_after,
        msg_id=entry_msg_id,
    )


__all__ = [
    "CallbackFlowSG",
    "create_callback_flow_router",
    "enter_return_flow",
]
