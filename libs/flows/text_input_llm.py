"""TextInputWithLLMFlow constructor -- FSM transitions only.

Returns a Router with the 4-state FSM (waiting_input -> waiting_confirm;
waiting_confirm/EDIT -> waiting_manual -> waiting_manual_confirm). LLM call
lives in `_on_input` and resolves via Dishka @inject (REQUEST-scope).

SAVE and CANCEL handlers are registered by the CONSUMER on the parent
router (see .claude/rules/handlers.md §37). Consumer uses the public
helper `build_save_context(cb, state, entity_id_key)` to unpack FSM data
into a SaveContext.

Safety: the flow relies on Dispatcher(events_isolation=...) serializing
concurrent clicks per FSM key. main.py enables this (S1b). If a future
refactor disables isolation for throughput, parallel LLM calls + double
state writes can corrupt the flow -- see PM-S3-1.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Final, Literal

import structlog
from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Filter
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message
from potential.models.llm import NormalizedResult
from potential.services.protocols import LLMNormalizer

logger = structlog.get_logger(__name__)

# Phase S11 PM-S11-2: matches `_SHORT_MAX` in `potential.services.llm_normalizer`.
# Kept duplicated here to avoid `libs/` → `potential/` cross-layer import.
_MANUAL_SHORT_MAX: Final[int] = 20


def _extract_contact_id(callback_data: CallbackData | None) -> int | None:
    """Read `contact_id` from the unpacked callback_data, if present.

    Phase S6-0b: sub-card CallbackData carries `contact_id` directly so a
    fresh entry after `state.clear()` does not depend on FSM data. Returns
    None when the field is absent (e.g. legacy callbacks without it) -- the
    flow then falls back to reading FSM as before.
    """
    if callback_data is None:
        return None
    raw = getattr(callback_data, "contact_id", None)
    if raw is None:
        return None
    return int(raw)


class FlowStepAction(StrEnum):
    SAVE = "save"
    EDIT = "edit"
    CANCEL = "cancel"


class FlowStepCb(CallbackData, prefix="fls"):
    step: FlowStepAction


@dataclass(frozen=True, slots=True)
class SaveContext:
    """Data passed to the consumer's SAVE handler on final save.

    `entity_id` is opaque to `libs/flows/` -- consumer puts whatever it needs
    into FSM data under `config.entity_id_key` on entry, we just pass it
    through. In the potential domain it is `contact_id`.
    """

    telegram_id: int
    entity_id: int
    thread_id: int
    entry_msg_id: int
    reason_ru: str
    reason_uz: str
    original_lang: str
    normalized_by_llm: bool
    # Phase S12 — 4-field LLM contract. `reason_*` aliases map to `short_*`
    # for one cycle; consumers should migrate to `short_*` / `full_*` and the
    # `reason_*` fields will be removed in S13.
    short_ru: str = ""
    short_uz: str = ""
    full_ru: str = ""
    full_uz: str = ""


AsyncStrGetter = Callable[[int, int, str], Awaitable[str]]
AsyncConfirmGetter = Callable[..., Awaitable[str]]  # kwargs: original, normalized


@dataclass(frozen=True, slots=True)
class TextInputLLMConfig:
    states: type[StatesGroup]
    entry_filter: Filter
    prompt_text: AsyncStrGetter
    confirm_text: AsyncConfirmGetter
    manual_prompt_text: AsyncStrGetter
    llm_failed_text: AsyncConfirmGetter  # kwargs: original
    btn_save_label: str
    btn_edit_label: str
    btn_cancel_label: str
    # FSM data key the consumer populates on entry (potential uses "contact_id").
    entity_id_key: str = "contact_id"
    # Phase S11 — pick between "bilingual" (full normalization) and "short"
    # (≤20-char list summary for Track C). Default preserves existing flows.
    llm_method: Literal["bilingual", "short"] = "bilingual"

    def __post_init__(self) -> None:
        required = {
            "waiting_input",
            "waiting_confirm",
            "waiting_manual",
            "waiting_manual_confirm",
        }
        names = {s.split(":")[-1] for s in self.states.__state_names__}
        missing = required - names
        if missing:
            msg = f"States group missing required members: {sorted(missing)}"
            raise ValueError(msg)

    def state(self, name: str) -> State:
        """Resolve a State on the consumer's StatesGroup by attribute name.

        Works around mypy/Pyright not seeing attributes defined by
        StatesGroup's metaclass.
        """
        resolved = getattr(self.states, name)
        if not isinstance(resolved, State):
            msg = f"States group attribute {name!r} is not a State"
            raise TypeError(msg)
        return resolved


async def build_save_context(
    cb: CallbackQuery,
    state: FSMContext,
    entity_id_key: str = "contact_id",
) -> SaveContext:
    """Public helper: consumer's @inject SAVE handler uses this to build ctx.

    Reads FSM data populated by `_on_input` / `_on_manual_input`. Does NOT
    call `state.clear()` -- consumer is responsible for clearing before
    business logic (PM-S3-4). Raises `KeyError` if FSM data is missing
    (caller should guard with `data.get(...)` early return if it's a
    recoverable edge case, but by default the missing data indicates a
    programmer error or FSM TTL expiry -- let it propagate to middleware).
    """
    assert cb.from_user is not None
    data = await state.get_data()
    short_ru = str(data["normalized_ru"])
    short_uz = str(data["normalized_uz"])
    full_ru = str(data.get("full_ru", short_ru))
    full_uz = str(data.get("full_uz", short_uz))
    return SaveContext(
        telegram_id=cb.from_user.id,
        entity_id=int(data[entity_id_key]),
        thread_id=int(data["entry_thread_id"]),
        entry_msg_id=int(data["entry_msg_id"]),
        reason_ru=short_ru,
        reason_uz=short_uz,
        original_lang=str(data["source_lang"]),
        normalized_by_llm=bool(data["normalized_by_llm"]),
        short_ru=short_ru,
        short_uz=short_uz,
        full_ru=full_ru,
        full_uz=full_uz,
    )


def _kb_confirm(
    confirm_label: str,
    edit_label: str,
    cancel_label: str,
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=confirm_label,
                    callback_data=FlowStepCb(step=FlowStepAction.SAVE).pack(),
                ),
                InlineKeyboardButton(
                    text=edit_label,
                    callback_data=FlowStepCb(step=FlowStepAction.EDIT).pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text=cancel_label,
                    callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                ),
            ],
        ],
    )


def _kb_cancel_only(cancel_label: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=cancel_label,
                    callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                ),
            ],
        ],
    )


def create_text_input_llm_router(config: TextInputLLMConfig) -> Router:
    """Build the Router for one TextInputWithLLMFlow instance (FSM only)."""
    router = Router(name=f"text_input_llm:{config.states.__full_group_name__}")

    @router.callback_query(config.entry_filter)
    async def _on_entry(
        cb: CallbackQuery,
        state: FSMContext,
        callback_data: CallbackData | None = None,
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert isinstance(cb.message, Message)
        # PM-S6-0b: read contact_id from the unpacked callback_data so a fresh
        # SAVE that called `state.clear()` does not break entry. Inner steps
        # (waiting_input -> waiting_confirm) keep reading FSM (the flow
        # contract is unchanged after entry).
        contact_id_from_cb = _extract_contact_id(callback_data)
        if contact_id_from_cb is not None:
            entry_data: dict[str, Any] = {config.entity_id_key: contact_id_from_cb}
            await state.update_data(entry_data)
        data = await state.get_data()
        entity_id = int(data[config.entity_id_key])
        lang = _lang_var.get()
        text = await config.prompt_text(cb.from_user.id, entity_id, lang)
        await state.update_data(
            entry_thread_id=cb.message.message_thread_id or 0,
            entry_msg_id=cb.message.message_id,
        )
        await state.set_state(config.state("waiting_input"))
        await edit_message(
            cb.bot,
            chat_id=cb.from_user.id,
            message_id=cb.message.message_id,
            text=text,
            reply_markup=_kb_cancel_only(config.btn_cancel_label),
        )
        logger.info(
            "pipeline_flow_started",
            flow_type=router.name,
            contact_id=entity_id,
            telegram_id=cb.from_user.id,
        )

    @router.message(config.state("waiting_input"), F.text)
    @inject
    async def _on_input(
        msg: Message,
        state: FSMContext,
        llm: FromDishka[LLMNormalizer],
    ) -> None:
        assert msg.from_user is not None
        assert msg.bot is not None
        # Delete trainee's message immediately per UI rule 3 (potential-pipeline.md).
        # Best-effort: user may have deleted it first / bot lost rights.
        try:
            await msg.delete()
        except TelegramAPIError as e:
            logger.debug(
                "flow_input_delete_failed",
                telegram_id=msg.from_user.id,
                error=type(e).__name__,
            )

        lang = _lang_var.get()
        if config.llm_method == "short":
            result: NormalizedResult = await llm.normalize_short(
                msg.text or "",
                source_lang=lang,  # type: ignore[arg-type]
            )
        else:
            result = await llm.normalize_bilingual(
                msg.text or "",
                source_lang=lang,  # type: ignore[arg-type]
            )
        await state.update_data(
            original_text=msg.text or "",
            source_lang=lang,
            normalized_ru=result.short_ru,
            normalized_uz=result.short_uz,
            full_ru=result.full_ru,
            full_uz=result.full_uz,
            normalized_by_llm=result.normalized_by_llm,
            llm_failed=result.llm_failed,
        )
        await state.set_state(config.state("waiting_confirm"))

        data = await state.get_data()
        shown = result.short_ru if lang == "ru" else result.short_uz
        render_text = await (
            config.llm_failed_text if result.llm_failed else config.confirm_text
        )(
            msg.from_user.id,
            int(data[config.entity_id_key]),
            lang,
            original=msg.text or "",
            normalized=shown,
        )
        await edit_message(
            msg.bot,
            chat_id=msg.from_user.id,
            message_id=int(data["entry_msg_id"]),
            text=render_text,
            reply_markup=_kb_confirm(
                config.btn_save_label,
                config.btn_edit_label,
                config.btn_cancel_label,
            ),
        )
        logger.info(
            "pipeline_flow_step",
            flow_type=router.name,
            step="waiting_confirm",
            contact_id=int(data[config.entity_id_key]),
            telegram_id=msg.from_user.id,
        )

    @router.callback_query(
        config.state("waiting_confirm"),
        FlowStepCb.filter(F.step == FlowStepAction.EDIT),
    )
    async def _on_edit_to_manual(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        data = await state.get_data()
        lang = _lang_var.get()
        prompt = await config.manual_prompt_text(
            cb.from_user.id,
            int(data[config.entity_id_key]),
            lang,
        )
        await state.set_state(config.state("waiting_manual"))
        await edit_message(
            cb.bot,
            chat_id=cb.from_user.id,
            message_id=int(data["entry_msg_id"]),
            text=prompt,
            reply_markup=_kb_cancel_only(config.btn_cancel_label),
        )

    @router.message(config.state("waiting_manual"), F.text)
    async def _on_manual_input(msg: Message, state: FSMContext) -> None:
        assert msg.from_user is not None
        assert msg.bot is not None
        try:
            await msg.delete()
        except TelegramAPIError as e:
            logger.debug(
                "flow_manual_delete_failed",
                telegram_id=msg.from_user.id,
                error=type(e).__name__,
            )
        lang = _lang_var.get()
        text_raw = msg.text or ""
        # Phase S11 PM-S11-2: when the flow is configured for the ≤20-char
        # short summary (Track C ENTRY), apply the same clamp on the manual
        # path that the LLM path enforces — otherwise a trainee who clicks
        # "Edit" can persist any-length text and break list rendering width.
        if config.llm_method == "short":
            text_raw = text_raw[:_MANUAL_SHORT_MAX].rstrip()
        # Phase S12: manual path populates both `normalized_*` (short) and
        # `full_*` from the raw trainee text — no LLM call, so the long
        # version equals the short version for this code path.
        await state.update_data(
            normalized_ru=text_raw,
            normalized_uz=text_raw,
            full_ru=text_raw,
            full_uz=text_raw,
            normalized_by_llm=False,
            llm_failed=False,
            source_lang=lang,
        )
        await state.set_state(config.state("waiting_manual_confirm"))
        data = await state.get_data()
        shown_text = await config.confirm_text(
            msg.from_user.id,
            int(data[config.entity_id_key]),
            lang,
            original=text_raw,
            normalized=text_raw,
        )
        await edit_message(
            msg.bot,
            chat_id=msg.from_user.id,
            message_id=int(data["entry_msg_id"]),
            text=shown_text,
            reply_markup=_kb_confirm(
                config.btn_save_label,
                config.btn_edit_label,
                config.btn_cancel_label,
            ),
        )

    @router.callback_query(
        config.state("waiting_manual_confirm"),
        FlowStepCb.filter(F.step == FlowStepAction.EDIT),
    )
    async def _on_manual_edit_back(cb: CallbackQuery, state: FSMContext) -> None:
        # Same as waiting_confirm EDIT -> switch to waiting_manual.
        await _on_edit_to_manual(cb, state)

    return router
