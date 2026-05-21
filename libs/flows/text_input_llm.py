"""TextInputWithLLMFlow — one-step save FSM (Phase S12).

Phase S12 design (per `docs/plans/2026-04-30-phase-s12.md` T8):
  - 1 FSM state per flow: `waiting_input` (was: 4 states).
  - Closed events are immutable — no edit / manual fallback / confirm screen.
  - One-step save: trainee text → LLM → SaveContext → consumer SAVE inline.

The constructor returns a Router that registers ONLY the entry transition
(callback → `waiting_input`). The trainee-message handler
(`@router.message(SG.waiting_input, F.text)`) is registered by the CONSUMER on
the parent router with `@inject` so it can pull `FromDishka[LLMNormalizer]`
plus their service/card_fetcher/bot deps in one place. The consumer calls
`normalize_text_input(...)` and then runs the SAVE.

Safety: the flow relies on `Dispatcher(events_isolation=...)` serializing
concurrent clicks per FSM key (main.py enables this since S1b). If a future
refactor disables isolation for throughput, parallel LLM calls + double FSM
writes can corrupt the flow — see PM-S3-1.
"""

from __future__ import annotations

import contextlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Final, Literal

import structlog
from aiogram import Router
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from aiogram.filters import Filter
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardMarkup,
    Message,
)

from libs.i18n import _lang_var
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from potential.models.llm import NormalizedResult
from potential.services.protocols import LLMNormalizer

logger = structlog.get_logger(__name__)

# Phase S11 PM-S11-2: matches `_SHORT_MAX` in `potential.services.llm_normalizer`.
_MANUAL_SHORT_MAX: Final[int] = 35


def _extract_contact_id(callback_data: CallbackData | None) -> int | None:
    """Read `contact_id` from the unpacked callback_data, if present."""
    if callback_data is None:
        return None
    raw = getattr(callback_data, "contact_id", None)
    if raw is None:
        return None
    return int(raw)


class FlowStepAction(StrEnum):
    """Phase S12 — only CANCEL remains (SAVE/EDIT removed with confirm screen)."""

    CANCEL = "cancel"


class FlowStepCb(CallbackData, prefix="fls"):
    step: FlowStepAction


@dataclass(frozen=True, slots=True)
class SaveContext:
    """Data passed to the consumer's SAVE handler on final save.

    Phase S13 sub-scope D: `error_category` is `None` on success and one of
    "transient"/"system"/"content" on LLM failure (mirrors NormalizedResult).
    Consumers route to a banner based on this; the trainee re-enters via the
    same flow once LLM is back.

    Phase S13 sub-scope F: dropped `reason_ru`/`reason_uz` property aliases —
    consumers migrated to canonical `short_*`/`full_*`.
    """

    telegram_id: int
    entity_id: int
    thread_id: int
    entry_msg_id: int
    short_ru: str
    short_uz: str
    full_ru: str
    full_uz: str
    original_lang: str
    normalized_by_llm: bool
    llm_failed: bool
    error_category: Literal["transient", "system", "content"] | None = None


AsyncStrGetter = Callable[[int, int, str], Awaitable[str]]
AsyncScreenBuilder = Callable[[int, int, Any], Awaitable[str]]


async def _prepend_screen_header(
    prompt: str,
    *,
    screen_builder: AsyncScreenBuilder | None,
    telegram_id: int,
    entity_id: int,
    container: Any,
) -> str:
    """Prepend a flow-screen header block to the prompt text.

    Shared by text_input_llm, date_picker, and preconfirm entry handlers.
    Returns the prompt unchanged when screen_builder or container is absent.
    """
    if screen_builder and container:
        header_block = await screen_builder(telegram_id, entity_id, container)
        return f"{header_block}\n\n{prompt}"
    return prompt


@dataclass(frozen=True, slots=True)
class TextInputLLMConfig:
    """Phase S12 — slimmed-down config (no confirm/manual/manual_confirm)."""

    states: type[StatesGroup]
    entry_filter: Filter
    prompt_text: AsyncStrGetter
    btn_cancel_label: str
    entity_id_key: str = "contact_id"
    llm_method: Literal["bilingual", "short"] = "bilingual"
    screen_builder: AsyncScreenBuilder | None = None
    dynamic_prompt: AsyncScreenBuilder | None = None

    def __post_init__(self) -> None:
        names = {s.split(":")[-1] for s in self.states.__state_names__}
        if "waiting_input" not in names:
            msg = "States group must define `waiting_input`"
            raise ValueError(msg)

    def state(self, name: str) -> State:
        resolved = getattr(self.states, name)
        if not isinstance(resolved, State):
            msg = f"States group attribute {name!r} is not a State"
            raise TypeError(msg)
        return resolved


async def normalize_text_input(
    msg: Message,
    state: FSMContext,
    llm: LLMNormalizer,
    *,
    llm_method: Literal["bilingual", "short"] = "bilingual",
    entity_id_key: str = "contact_id",
) -> SaveContext:
    """Public helper — consumer invokes from their `@router.message(SG.waiting_input)`
    `@inject` handler. Does LLM normalization, populates FSM data, returns ctx.
    """
    assert msg.from_user is not None
    assert msg.bot is not None

    await msg.bot.send_chat_action(msg.chat.id, "typing")

    try:
        await msg.delete()
    except (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError) as e:
        logger.debug(
            "flow_input_delete_failed",
            telegram_id=msg.from_user.id,
            error=type(e).__name__,
        )

    from libs.templates.flows import FlowPrompts

    _tg_errors = (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError)
    toast: Message | None = None
    with contextlib.suppress(*_tg_errors):
        toast = await msg.answer(FlowPrompts.llm_processing_toast())

    lang = _lang_var.get()
    text_raw = msg.text or ""

    if llm_method == "short":
        result: NormalizedResult = await llm.normalize_short(
            text_raw,
            source_lang=lang,  # type: ignore[arg-type]
        )
    else:
        result = await llm.normalize_bilingual(
            text_raw,
            source_lang=lang,  # type: ignore[arg-type]
        )

    if toast:
        with contextlib.suppress(*_tg_errors):
            await toast.delete()

    short_ru = result.short_ru
    short_uz = result.short_uz
    if llm_method == "short":
        short_ru = short_ru[:_MANUAL_SHORT_MAX].rstrip()
        short_uz = short_uz[:_MANUAL_SHORT_MAX].rstrip()

    await state.update_data(
        original_text=text_raw,
        source_lang=lang,
        normalized_ru=short_ru,
        normalized_uz=short_uz,
        full_ru=result.full_ru,
        full_uz=result.full_uz,
        normalized_by_llm=result.normalized_by_llm,
        llm_failed=result.llm_failed,
        error_category=result.error_category,
    )

    data = await state.get_data()
    log_method = logger.warning if result.llm_failed else logger.info
    # Review-pr F3 + F4 — when LLM degrades, the bilingual fields are both
    # the raw trainee text (UZ user sees RU, vice-versa). Log at WARNING so
    # the data-quality issue is visible in TelegramErrorHandler aggregates.
    # Consumer SAVE proceeds (graceful degradation per architecture §3.12);
    # render layer should treat `normalized_by_llm=False` as an untranslated
    # fallback (S13 follow-up). PII-safe: only contact_id + length logged.
    log_method(
        "pipeline_flow_one_step_save",
        contact_id=int(data[entity_id_key]),
        telegram_id=msg.from_user.id,
        normalized_by_llm=result.normalized_by_llm,
        llm_failed=result.llm_failed,
        text_length=len(text_raw),
    )

    return SaveContext(
        telegram_id=msg.from_user.id,
        entity_id=int(data[entity_id_key]),
        thread_id=int(data["entry_thread_id"]),
        entry_msg_id=int(data["entry_msg_id"]),
        short_ru=short_ru,
        short_uz=short_uz,
        full_ru=result.full_ru,
        full_uz=result.full_uz,
        original_lang=lang,
        normalized_by_llm=result.normalized_by_llm,
        llm_failed=result.llm_failed,
        error_category=result.error_category,
    )


async def build_save_context(
    cb: CallbackQuery,
    state: FSMContext,
    entity_id_key: str = "contact_id",
) -> SaveContext:
    """Backward-compat helper — preconfirm flow's manual-confirm SAVE button
    still uses this. Direct consumers use `normalize_text_input` instead.
    """
    assert cb.from_user is not None
    data = await state.get_data()
    short_ru = str(data["normalized_ru"])
    short_uz = str(data["normalized_uz"])
    full_ru = str(data.get("full_ru", short_ru))
    full_uz = str(data.get("full_uz", short_uz))
    raw_category = data.get("error_category")
    error_category: Literal["transient", "system", "content"] | None
    if raw_category in ("transient", "system", "content"):
        error_category = raw_category
    else:
        error_category = None
    return SaveContext(
        telegram_id=cb.from_user.id,
        entity_id=int(data[entity_id_key]),
        thread_id=int(data["entry_thread_id"]),
        entry_msg_id=int(data["entry_msg_id"]),
        short_ru=short_ru,
        short_uz=short_uz,
        full_ru=full_ru,
        full_uz=full_uz,
        original_lang=str(data["source_lang"]),
        normalized_by_llm=bool(data["normalized_by_llm"]),
        llm_failed=bool(data.get("llm_failed", False)),
        error_category=error_category,
    )


def _kb_cancel_only(cancel_label: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                styled_button(
                    cancel_label,
                    FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                    style="primary",
                ),
            ],
        ],
    )


def create_text_input_llm_router(config: TextInputLLMConfig) -> Router:
    """Build the Router for one TextInputWithLLMFlow instance.

    Phase S12 wires ONLY the entry transition (callback → `waiting_input`).
    The trainee-message handler is registered by the CONSUMER on the parent
    router with `@inject`.
    """
    router = Router(name=f"text_input_llm:{config.states.__full_group_name__}")

    @router.callback_query(config.entry_filter)
    async def _on_entry(
        cb: CallbackQuery,
        state: FSMContext,
        callback_data: CallbackData | None = None,
        dishka_container: Any = None,
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert isinstance(cb.message, Message)
        contact_id_from_cb = _extract_contact_id(callback_data)
        if contact_id_from_cb is not None:
            entry_data: dict[str, Any] = {config.entity_id_key: contact_id_from_cb}
            await state.update_data(entry_data)
        data = await state.get_data()
        entity_id = int(data[config.entity_id_key])
        lang = _lang_var.get()
        if config.dynamic_prompt and dishka_container:
            prompt = await config.dynamic_prompt(
                cb.from_user.id,
                entity_id,
                dishka_container,
            )
        else:
            prompt = await config.prompt_text(cb.from_user.id, entity_id, lang)
        text = await _prepend_screen_header(
            prompt,
            screen_builder=config.screen_builder,
            telegram_id=cb.from_user.id,
            entity_id=entity_id,
            container=dishka_container,
        )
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

    return router
