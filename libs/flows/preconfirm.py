"""PreconfirmTextInputFlow -- step-0 suggestion chooser + nested TextInputWithLLMFlow.

Constructor registers:
  - `_on_entry`: step0_suggestions FSM transition
  - `_on_manual_fallthrough`: step0 -> inner.waiting_input transition

CONSUMER registers (on the same parent router, via @inject):
  - PICK handler (on step0_suggestions state, SugCb with action=PICK)
  - CANCEL handler (on step0_suggestions state, FlowStepCb with step=CANCEL)
  - Inner TextInputWithLLMFlow SAVE + CANCEL (see libs/flows/text_input_llm.py).

Consumer uses `build_suggestion_context(cb, state, callback_data)` — returns
`(SaveContext, Suggestion) | None`. None means stale idx (post-restart);
consumer short-circuits silently, libs/flows logs the warning once.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, TypedDict

import structlog
from aiogram import F, Router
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

from libs.flows.text_input_llm import (
    AsyncScreenBuilder,
    FlowStepAction,
    FlowStepCb,
    SaveContext,
    TextInputLLMConfig,
    _prepend_screen_header,
    create_text_input_llm_router,
)
from libs.i18n import _lang_var
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class Suggestion:
    code: str
    label: str
    reason_ru: str
    reason_uz: str


class _SuggestionDict(TypedDict):
    """FSM-data shape for persisted suggestions -- survives Redis round-trip."""

    code: str
    label: str
    reason_ru: str
    reason_uz: str


class _SugAction(StrEnum):
    PICK = "pick"
    MANUAL = "manual"


class SugCb(CallbackData, prefix="sug"):
    action: _SugAction
    idx: int = 0  # index into Suggestions list; 0 for MANUAL (ignored)


AsyncSuggestionBuilder = Callable[[int, int, str], Awaitable[list[Suggestion]]]
AsyncPromptGetter = Callable[[int, int, str], Awaitable[str]]


@dataclass(frozen=True, slots=True)
class PreconfirmConfig:
    states: type[StatesGroup]  # must define step0_suggestions + the 4 inner states
    entry_filter: Filter
    prompt_text: AsyncPromptGetter  # "Возможные причины..."
    suggestion_builder: AsyncSuggestionBuilder
    manual_button_label: str  # "✏️ Своя причина"
    btn_cancel_label: str
    text_input: TextInputLLMConfig  # inner config (re-used)
    entity_id_key: str = "contact_id"
    screen_builder: AsyncScreenBuilder | None = None

    def __post_init__(self) -> None:
        names = {s.split(":")[-1] for s in self.states.__state_names__}
        if "step0_suggestions" not in names:
            msg = "PreconfirmConfig.states must define `step0_suggestions`"
            raise ValueError(msg)

    def state(self, name: str) -> State:
        resolved = getattr(self.states, name)
        if not isinstance(resolved, State):
            msg = f"States group attribute {name!r} is not a State"
            raise TypeError(msg)
        return resolved


async def build_suggestion_context(
    cb: CallbackQuery,
    state: FSMContext,
    callback_data: SugCb,
    entity_id_key: str = "contact_id",
) -> tuple[SaveContext, Suggestion] | None:
    """Public helper: consumer's PICK handler uses this to unpack suggestion.

    Returns None on stale idx (e.g. user kept an old keyboard around across
    a bot restart or a second window) — consumer short-circuits silently;
    libs/flows logs the warning once. Does NOT clear state; consumer clears
    before business logic (PM-S3-4).
    """
    assert cb.from_user is not None
    data = await state.get_data()
    raw: list[_SuggestionDict] = data.get("suggestions", [])
    if callback_data.idx >= len(raw):
        logger.warning(
            "preconfirm_stale_pick",
            telegram_id=cb.from_user.id,
            idx=callback_data.idx,
            available=len(raw),
        )
        return None
    s_raw = raw[callback_data.idx]
    suggestion = Suggestion(
        code=s_raw["code"],
        label=s_raw["label"],
        reason_ru=s_raw["reason_ru"],
        reason_uz=s_raw["reason_uz"],
    )
    lang = str(data.get("source_lang") or _lang_var.get())
    ctx = SaveContext(
        telegram_id=cb.from_user.id,
        entity_id=int(data[entity_id_key]),
        thread_id=int(data["entry_thread_id"]),
        entry_msg_id=int(data["entry_msg_id"]),
        short_ru=suggestion.reason_ru,
        short_uz=suggestion.reason_uz,
        full_ru=suggestion.reason_ru,
        full_uz=suggestion.reason_uz,
        original_lang=lang,
        normalized_by_llm=False,
        llm_failed=False,
    )
    return ctx, suggestion


def create_preconfirm_router(config: PreconfirmConfig) -> Router:
    router = Router(name=f"preconfirm:{config.states.__full_group_name__}")
    # Include the inner TextInputWithLLMFlow as a child router -- FSM states
    # must be unique between step-0 and inner states (enforced by the config
    # author using the same StatesGroup with disjoint state names).
    router.include_router(create_text_input_llm_router(config.text_input))

    def _kb(suggestions: list[Suggestion]) -> InlineKeyboardMarkup:
        rows: list[list[InlineKeyboardButton]] = [
            [
                styled_button(
                    s.label,
                    SugCb(action=_SugAction.PICK, idx=idx).pack(),
                    style="primary",
                ),
            ]
            for idx, s in enumerate(suggestions)
        ]
        rows.append(
            [
                styled_button(
                    config.manual_button_label,
                    SugCb(action=_SugAction.MANUAL).pack(),
                    style="primary",
                ),
            ]
        )
        rows.append(
            [
                styled_button(
                    config.btn_cancel_label,
                    FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                    style="primary",
                ),
            ]
        )
        return InlineKeyboardMarkup(inline_keyboard=rows)

    @router.callback_query(config.entry_filter)
    async def _on_entry(
        cb: CallbackQuery,
        state: FSMContext,
        dishka_container: Any = None,
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert isinstance(cb.message, Message)
        data = await state.get_data()
        entity_id = int(data[config.entity_id_key])
        lang = _lang_var.get()
        suggestions = await config.suggestion_builder(
            cb.from_user.id,
            entity_id,
            lang,
        )
        prompt = await config.prompt_text(cb.from_user.id, entity_id, lang)
        text = await _prepend_screen_header(
            prompt,
            screen_builder=config.screen_builder,
            telegram_id=cb.from_user.id,
            entity_id=entity_id,
            container=dishka_container,
        )
        persisted: list[_SuggestionDict] = [
            {
                "code": s.code,
                "label": s.label,
                "reason_ru": s.reason_ru,
                "reason_uz": s.reason_uz,
            }
            for s in suggestions
        ]
        await state.update_data(
            entry_thread_id=cb.message.message_thread_id or 0,
            entry_msg_id=cb.message.message_id,
            suggestions=persisted,
        )
        await state.set_state(config.state("step0_suggestions"))
        await edit_message(
            cb.bot,
            chat_id=cb.from_user.id,
            message_id=cb.message.message_id,
            text=text,
            reply_markup=_kb(suggestions),
        )

    @router.callback_query(
        config.state("step0_suggestions"),
        SugCb.filter(F.action == _SugAction.MANUAL),
    )
    async def _on_manual_fallthrough(
        cb: CallbackQuery,
        state: FSMContext,
        dishka_container: Any = None,
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        data = await state.get_data()
        entity_id = int(data[config.entity_id_key])
        lang = _lang_var.get()
        prompt = await config.text_input.prompt_text(
            cb.from_user.id,
            entity_id,
            lang,
        )
        text = await _prepend_screen_header(
            prompt,
            screen_builder=config.screen_builder,
            telegram_id=cb.from_user.id,
            entity_id=entity_id,
            container=dishka_container,
        )
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    styled_button(
                        config.btn_cancel_label,
                        FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                        style="primary",
                    ),
                ]
            ],
        )
        await state.set_state(config.text_input.state("waiting_input"))
        await edit_message(
            cb.bot,
            chat_id=cb.from_user.id,
            message_id=int(data["entry_msg_id"]),
            text=text,
            reply_markup=kb,
        )

    return router
