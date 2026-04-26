"""Archive flow consumer for `PreconfirmTextInputFlow` (Phase S6 Phase 8).

Wires the `[🗑 В архив]` flow:

  Step 0  -- preconfirm: builds auto-criteria suggestions from `Contact` data
            (+ optional doctor-reject reuse when `card.mode == REJECTED`).
            Trainee picks one OR taps `✏️ Своя причина` (manual fallback).
  Step 1+ -- inner `TextInputWithLLMFlow`: text → LLM normalize → confirm /
            edit / save.
  Final   -- `ArchiveService.archive_contact(...)` writes the
            `CONTACT_ARCHIVED` event + flips status='archived' + invokes
            `move_to_trash` RPC inside one transaction. Card edits into the
            "В архиве с DD.MM" confirmation card with a single
            `[◀ К списку]` button.

Routing: dispatched from `card.py::handle_pot_card_action` via the
`enter_archive_flow` function — same pattern as `enter_period_picker` (the
PreconfirmConfig uses `_NeverEntry` so the constructor never registers an
entry-by-filter handler that would race the broader `PotCard.filter()` on
the card router).

State management (handlers.md §38):
  * SAVE handlers call `state.clear()` BEFORE business logic (idempotent
    retries safe).
  * CANCEL handlers call `state.set_state(None)` to preserve FSM data so the
    re-render of the previous screen still has `contact_id`.

`reason_code` mapping per `archive-flow.md` §"События в БД":
  * `auto_criteria` — picked one of the data-driven suggestions
    (criteria_matched=[the_code]).
  * `doctor_reject_reused` — picked the doctor-rejection reuse suggestion
    (criteria_matched=[]).
  * `manager_custom` — went through the manual text-input flow
    (criteria_matched=[]).

NO PII in logs (Phase 0 logging contract): only event_id / contact_id /
telegram_id / reason_code / criteria_codes are logged.
"""

from __future__ import annotations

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
from potential.errors import ArchiveWriteError
from potential.features.potential_pipeline.handlers.archive.auto_criteria import (
    build_archive_suggestions,
)
from potential.features.potential_pipeline.render.archive_confirm import (
    fire_and_forget_archive_confirm_render,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.templates.archive_flow import (
    ArchiveFlowTemplates,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.models.card_data import PotentialCardData
from potential.services.protocols import CardFetcher, ContactArchiver

logger = structlog.get_logger(__name__)


class ArchiveFlowSG(StatesGroup):
    """FSM states for the archive flow.

    `step0_suggestions` is the preconfirm chooser; the four `waiting_*`
    states are inherited from the inner `TextInputWithLLMFlow` shape.
    Names match the libs/flows contract (`PreconfirmConfig.__post_init__`
    + `TextInputLLMConfig.__post_init__` validators).
    """

    step0_suggestions = State()
    waiting_input = State()
    waiting_confirm = State()
    waiting_manual = State()
    waiting_manual_confirm = State()


class _NeverEntry(Filter):
    """Entry happens via `enter_archive_flow` from card.py, never via filter.

    Mirrors `period_waiting_picker._NeverEntry` — keeps the PreconfirmTextInputFlow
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
    """Placeholder — the real builder needs Contact + card_mode + final, which
    are NOT in the libs/flows callback signature.

    `enter_archive_flow` builds suggestions UPFRONT and persists them via
    `state.update_data(suggestions=[...])` BEFORE the preconfirm router takes
    over, so this builder is never invoked by libs/flows. Returning an empty
    list keeps the contract honest if the FSM ever lands here through a
    misconfigured entry.
    """
    _ = telegram_id, entity_id, lang
    return []


async def _prompt_with_suggestions(
    telegram_id: int,
    entity_id: int,
    lang: str,
) -> str:
    _ = telegram_id, entity_id, lang
    return ArchiveFlowTemplates.prompt_with_suggestions()


async def _text_prompt(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return ArchiveFlowTemplates.text_prompt()


async def _text_confirm(
    telegram_id: int,
    entity_id: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang
    return ArchiveFlowTemplates.text_confirm(original=original, normalized=normalized)


async def _text_manual(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return ArchiveFlowTemplates.text_manual_prompt()


async def _text_llm_failed(
    telegram_id: int,
    entity_id: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang, normalized
    return ArchiveFlowTemplates.text_llm_failed(original=original)


# ---- enter_archive_flow: dispatched from card.py ------------------------


async def enter_archive_flow(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    card: PotentialCardData,
) -> None:
    """Set up the preconfirm step 0 directly from a pre-fetched card.

    Called by `handle_pot_card_action` for `CardAction.ARCHIVE` (NORMAL +
    REJECTED + OTHER_ACTIVE modes — archive is always available). Builds
    auto-criteria suggestions UPFRONT (using fields that the libs/flows
    suggestion-builder Callable can't see), persists them in FSM, and edits
    the main message into the chooser keyboard. Bypasses the libs/flows
    `_on_entry` because we already have the card data the suggestion builder
    needs.
    """
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None

    lang = _lang_var.get()
    final_reason_ru = card.final.reason_ru if card.final is not None else None
    final_reason_uz = card.final.reason_uz if card.final is not None else None

    suggestions = build_archive_suggestions(
        card.contact,
        lang,
        card_mode=card.mode,
        final_reason_ru=final_reason_ru,
        final_reason_uz=final_reason_uz,
    )
    persisted = [
        {
            "code": s.code,
            "label": s.label,
            "reason_ru": s.reason_ru,
            "reason_uz": s.reason_uz,
        }
        for s in suggestions
    ]
    thread_id = getattr(callback.message, "message_thread_id", None) or 0
    await state.update_data(
        contact_id=card.contact.id,
        entry_thread_id=thread_id,
        entry_msg_id=callback.message.message_id,
        source_lang=lang,
        suggestions=persisted,
    )
    await state.set_state(ArchiveFlowSG.step0_suggestions)

    text = (
        ArchiveFlowTemplates.prompt_with_suggestions()
        if suggestions
        else ArchiveFlowTemplates.prompt_no_suggestions()
    )
    kb = _build_step0_keyboard(suggestions)
    await edit_message(
        callback.bot,
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        text=text,
        reply_markup=kb,
    )
    logger.info(
        "archive_flow_entered",
        telegram_id=callback.from_user.id,
        contact_id=card.contact.id,
    )
    logger.debug(
        "archive_suggestions_built",
        telegram_id=callback.from_user.id,
        contact_id=card.contact.id,
        criteria_codes=sorted({s.code for s in suggestions}),
        count=len(suggestions),
    )


def _build_step0_keyboard(suggestions: list[Suggestion]) -> InlineKeyboardMarkup:
    """Step-0 keyboard: one row per suggestion + manual + cancel.

    Mirrors `libs/flows/preconfirm._kb` — kept local because the libs/flows
    private helper is not exported and we want full control over the row
    layout (adding combined "all criteria" buttons in a future iteration).
    """
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text=s.label,
                callback_data=SugCb(action=_SugAction.PICK, idx=idx).pack(),
            ),
        ]
        for idx, s in enumerate(suggestions)
    ]
    rows.append(
        [
            InlineKeyboardButton(
                text=ArchiveFlowTemplates.btn_manual(),
                callback_data=SugCb(action=_SugAction.MANUAL).pack(),
            ),
        ],
    )
    rows.append(
        [
            InlineKeyboardButton(
                text=ArchiveFlowTemplates.btn_cancel(),
                callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            ),
        ],
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ---- consumer router: PICK / inner SAVE / CANCEL handlers ----------------


def create_archive_flow_router() -> Router:
    """FSM constructor (preconfirm + inner text_input) + consumer @inject handlers."""
    text_config = TextInputLLMConfig(
        states=ArchiveFlowSG,
        entry_filter=_NeverEntry(),
        prompt_text=_text_prompt,
        confirm_text=_text_confirm,
        manual_prompt_text=_text_manual,
        llm_failed_text=_text_llm_failed,
        btn_save_label=ArchiveFlowTemplates.btn_save(),
        btn_edit_label=ArchiveFlowTemplates.btn_edit(),
        btn_cancel_label=ArchiveFlowTemplates.btn_cancel(),
    )
    config = PreconfirmConfig(
        states=ArchiveFlowSG,
        entry_filter=_NeverEntry(),
        prompt_text=_prompt_with_suggestions,
        suggestion_builder=_suggestion_builder,
        manual_button_label=ArchiveFlowTemplates.btn_manual(),
        btn_cancel_label=ArchiveFlowTemplates.btn_cancel(),
        text_input=text_config,
    )
    parent = Router(name="archive_flow")
    parent.include_router(create_preconfirm_router(config))

    # ---- PICK on step-0 ------------------------------------------------

    @parent.callback_query(
        StateFilter(ArchiveFlowSG.step0_suggestions),
        SugCb.filter(F.action == _SugAction.PICK),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_pick(
        cb: CallbackQuery,
        state: FSMContext,
        callback_data: SugCb,
        callback_answer: CallbackAnswer,
        archiver: FromDishka[ContactArchiver],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        result = await build_suggestion_context(cb, state, callback_data)
        if result is None:
            # Stale idx (kept keyboard across restart) -- toast + return.
            assert cb.from_user is not None
            logger.info(
                "archive_pick_stale_idx",
                telegram_id=cb.from_user.id,
                idx=callback_data.idx,
            )
            callback_answer.text = MainCardTemplates.popup_session_expired()
            return
        ctx, suggestion = result
        if suggestion.code == "doctor_reject_reused":
            reason_code = "doctor_reject_reused"
            criteria: list[str] = []
        else:
            reason_code = "auto_criteria"
            criteria = [suggestion.code]
        # PM-S3-4: clear FSM BEFORE business logic so an idempotent retry
        # (double tap that races) finds a clean slate.
        await state.clear()
        await _archive_and_render(
            bot=bot,
            archiver=archiver,
            card_fetcher=card_fetcher,
            callback_answer=callback_answer,
            telegram_id=ctx.telegram_id,
            contact_id=ctx.entity_id,
            entry_msg_id=ctx.entry_msg_id,
            reason_code=reason_code,
            reason_ru=ctx.reason_ru,
            reason_uz=ctx.reason_uz,
            criteria_matched=criteria,
            original_lang=ctx.original_lang,
            normalized_by_llm=ctx.normalized_by_llm,
        )

    # ---- inner SAVE (text-input path) ----------------------------------

    @parent.callback_query(
        StateFilter(
            ArchiveFlowSG.waiting_confirm,
            ArchiveFlowSG.waiting_manual_confirm,
        ),
        FlowStepCb.filter(F.step == FlowStepAction.SAVE),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_save(
        cb: CallbackQuery,
        state: FSMContext,
        callback_answer: CallbackAnswer,
        archiver: FromDishka[ContactArchiver],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await build_save_context(cb, state)
        # PM-S3-4: clear FSM BEFORE business logic.
        await state.clear()
        await _archive_and_render(
            bot=bot,
            archiver=archiver,
            card_fetcher=card_fetcher,
            callback_answer=callback_answer,
            telegram_id=ctx.telegram_id,
            contact_id=ctx.entity_id,
            entry_msg_id=ctx.entry_msg_id,
            reason_code="manager_custom",
            reason_ru=ctx.reason_ru,
            reason_uz=ctx.reason_uz,
            criteria_matched=[],
            original_lang=ctx.original_lang,
            normalized_by_llm=ctx.normalized_by_llm,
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
                "archive_cancel_contact_not_found",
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


async def _archive_and_render(
    *,
    bot: Bot,
    archiver: ContactArchiver,
    card_fetcher: CardFetcher,
    callback_answer: CallbackAnswer,
    telegram_id: int,
    contact_id: int,
    entry_msg_id: int,
    reason_code: str,
    reason_ru: str,
    reason_uz: str,
    criteria_matched: list[str],
    original_lang: str,
    normalized_by_llm: bool,
) -> None:
    """Run `archive_contact` then re-fetch and render the confirmation card.

    Catches `ArchiveWriteError` so a duplicate / failed write surfaces as a
    bilingual toast on the existing main message instead of crashing the
    handler. The user-facing toast uses the SAME message_id (the trainee
    sees the original card unchanged with a popup).

    `ContactNotFoundError` from the post-archive `fetch_card` is wrapped by
    `TaskGroup` inside `TraineeCardService.fetch_card`, hence `except*`.
    """
    try:
        await archiver.archive_contact(
            contact_id=contact_id,
            telegram_id=telegram_id,
            reason_code=reason_code,
            reason_ru=reason_ru,
            reason_uz=reason_uz,
            criteria_matched=criteria_matched,
            original_lang=original_lang,
            normalized_by_llm=normalized_by_llm,
        )
    except ArchiveWriteError:
        logger.exception(
            "archive_write_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
            reason_code=reason_code,
        )
        callback_answer.text = MainCardTemplates.popup_save_failed_retry()
        # Best-effort: re-render the original main card so the trainee can
        # retry. Status didn't flip (txn rolled back), so the card mode is
        # still NORMAL/REJECTED/OTHER_ACTIVE.
        contact_missing = False
        try:
            card = await card_fetcher.fetch_card(
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
        except* ContactNotFoundError:
            contact_missing = True
        if contact_missing:
            return
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
        )
        return

    contact_missing = False
    try:
        card_after = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
    except* ContactNotFoundError:
        contact_missing = True
    if contact_missing:
        # Service committed; reader can't find the contact. Possible only if
        # the get_by_id_any fallback also fails (deleted between txn commit
        # and read — should never happen). Log and return — we cannot render
        # a confirmation card without a Contact row.
        logger.error(
            "archive_post_commit_contact_missing",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return
    fire_and_forget_archive_confirm_render(
        bot,
        telegram_id,
        card_after,
        msg_id=entry_msg_id,
    )


# Suppress unused-import flake from MainCardTemplates (kept for future
# popup-on-already-archived path the consumer may add).
_ = MainCardTemplates


__all__ = [
    "ArchiveFlowSG",
    "create_archive_flow_router",
    "enter_archive_flow",
]
