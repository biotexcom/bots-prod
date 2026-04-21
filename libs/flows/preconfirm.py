"""PreconfirmTextInputFlow -- step-0 suggestion chooser + nested TextInputWithLLMFlow.

Used by archive-flow and callback-flow. Step 0 lets trainee pick a ready
reason (auto-criteria for archive, history-last for callback) -- instant
save. Otherwise `[✏️ Своя причина]` falls through to a standard
TextInputWithLLMFlow.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, TypedDict

import structlog
from aiogram import Bot, F, Router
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
    FlowStepAction,
    FlowStepCb,
    SaveContext,
    TextInputLLMConfig,
    create_text_input_llm_router,
)
from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message

if TYPE_CHECKING:
    from potential.services.protocols import LLMNormalizer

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
OnSuggestionPicked = Callable[[SaveContext, Suggestion], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class PreconfirmConfig:
    states: type[StatesGroup]  # must define step0_suggestions + the 4 inner states
    entry_filter: Filter
    prompt_text: AsyncPromptGetter  # "Возможные причины..."
    suggestion_builder: AsyncSuggestionBuilder
    manual_button_label: str  # "✏️ Своя причина"
    btn_cancel_label: str
    on_suggestion_picked: OnSuggestionPicked
    text_input: TextInputLLMConfig  # inner config (re-used)
    cancel_to: Callable[[Bot, int, int, int], Awaitable[None]]
    entity_id_key: str = "contact_id"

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


def create_preconfirm_router(
    config: PreconfirmConfig,
    *,
    llm: LLMNormalizer,
) -> Router:
    router = Router(name=f"preconfirm:{config.states.__full_group_name__}")
    # Include the inner TextInputWithLLMFlow as a child router -- FSM states
    # must be unique between step-0 and inner states (enforced by the config
    # author using the same StatesGroup with disjoint state names).
    router.include_router(
        create_text_input_llm_router(config.text_input, llm=llm),
    )

    def _kb(suggestions: list[Suggestion]) -> InlineKeyboardMarkup:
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
                    text=config.manual_button_label,
                    callback_data=SugCb(action=_SugAction.MANUAL).pack(),
                ),
            ]
        )
        rows.append(
            [
                InlineKeyboardButton(
                    text=config.btn_cancel_label,
                    callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                ),
            ]
        )
        return InlineKeyboardMarkup(inline_keyboard=rows)

    @router.callback_query(config.entry_filter)
    async def _on_entry(cb: CallbackQuery, state: FSMContext) -> None:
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
        text = await config.prompt_text(cb.from_user.id, entity_id, lang)
        # Persist suggestions so PICK callback can look up by index across restarts.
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
        SugCb.filter(F.action == _SugAction.PICK),
    )
    async def _on_pick(
        cb: CallbackQuery,
        callback_data: SugCb,
        state: FSMContext,
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        raw = data["suggestions"]
        if callback_data.idx >= len(raw):
            logger.warning(
                "preconfirm_stale_pick",
                telegram_id=cb.from_user.id,
                idx=callback_data.idx,
                available=len(raw),
            )
            return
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
            entity_id=int(data[config.entity_id_key]),
            thread_id=int(data["entry_thread_id"]),
            entry_msg_id=int(data["entry_msg_id"]),
            reason_ru=suggestion.reason_ru,
            reason_uz=suggestion.reason_uz,
            original_lang=lang,
            normalized_by_llm=False,
        )
        # PM-S3-4: clear BEFORE on_suggestion_picked.
        await state.clear()
        await config.on_suggestion_picked(ctx, suggestion)

    @router.callback_query(
        config.state("step0_suggestions"),
        SugCb.filter(F.action == _SugAction.MANUAL),
    )
    async def _on_manual_fallthrough(
        cb: CallbackQuery,
        state: FSMContext,
    ) -> None:
        # Switch state to inner flow's waiting_input; inner router owns the rest.
        assert cb.from_user is not None
        assert cb.bot is not None
        data = await state.get_data()
        lang = _lang_var.get()
        text = await config.text_input.prompt_text(
            cb.from_user.id,
            int(data[config.entity_id_key]),
            lang,
        )
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=config.btn_cancel_label,
                        callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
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

    @router.callback_query(
        config.state("step0_suggestions"),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    async def _on_cancel_step0(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        data = await state.get_data()
        msg_id = int(data.get("entry_msg_id", 0))
        thread_id = int(data.get("entry_thread_id", 0))
        await state.clear()
        await config.cancel_to(cb.bot, cb.from_user.id, thread_id, msg_id)

    return router
