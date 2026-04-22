"""TextInputWithLLMFlow constructor -- 4-state FSM + LLM normalization.

Returns a Router that consumers include. All UI text is consumer-supplied;
this module holds only state machine, button callbacks (prefix 'fls'),
Redis FSM persistence, LLM orchestration, graceful-degradation branch.

Safety: the flow relies on Dispatcher(events_isolation=...) serializing
concurrent clicks per FSM key. main.py enables this (S1b). If a future
refactor disables isolation for throughput, parallel LLM calls + double
state writes can corrupt the flow -- see PM-S3-1.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

import structlog
from aiogram import Bot, F, Router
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

from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message
from potential.models.llm import NormalizedResult

if TYPE_CHECKING:
    from potential.services.protocols import LLMNormalizer

logger = structlog.get_logger(__name__)


class FlowStepAction(StrEnum):
    SAVE = "save"
    EDIT = "edit"
    CANCEL = "cancel"


class FlowStepCb(CallbackData, prefix="fls"):
    step: FlowStepAction


@dataclass(frozen=True, slots=True)
class SaveContext:
    """Data passed to the consumer's `on_save` callback on final save.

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
    on_save: Callable[[SaveContext], Awaitable[None]]
    # cancel_to: (bot, telegram_id, thread_id, entity_id, msg_id)
    cancel_to: Callable[[Bot, int, int, int, int], Awaitable[None]]
    btn_save_label: str
    btn_edit_label: str
    btn_cancel_label: str
    # FSM data key the consumer populates on entry (potential uses "contact_id").
    entity_id_key: str = "contact_id"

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


def create_text_input_llm_router(
    config: TextInputLLMConfig,
    *,
    llm: LLMNormalizer,
) -> Router:
    """Build the Router for one TextInputWithLLMFlow instance."""
    router = Router(name=f"text_input_llm:{config.states.__full_group_name__}")

    @router.callback_query(config.entry_filter)
    async def _on_entry(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert isinstance(cb.message, Message)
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
    async def _on_input(msg: Message, state: FSMContext) -> None:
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
        result: NormalizedResult = await llm.normalize_bilingual(
            msg.text or "",
            source_lang=lang,  # type: ignore[arg-type]
        )
        await state.update_data(
            original_text=msg.text or "",
            source_lang=lang,
            normalized_ru=result.reason_ru,
            normalized_uz=result.reason_uz,
            normalized_by_llm=result.normalized_by_llm,
            llm_failed=result.llm_failed,
        )
        await state.set_state(config.state("waiting_confirm"))

        data = await state.get_data()
        shown = result.reason_ru if lang == "ru" else result.reason_uz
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
        FlowStepCb.filter(F.step == FlowStepAction.SAVE),
    )
    async def _on_save_llm(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        data = await state.get_data()
        ctx = SaveContext(
            telegram_id=cb.from_user.id,
            entity_id=int(data[config.entity_id_key]),
            thread_id=int(data["entry_thread_id"]),
            entry_msg_id=int(data["entry_msg_id"]),
            reason_ru=str(data["normalized_ru"]),
            reason_uz=str(data["normalized_uz"]),
            original_lang=str(data["source_lang"]),
            normalized_by_llm=bool(data["normalized_by_llm"]),
        )
        # PM-S3-4: clear state BEFORE on_save -- if on_save fails, fresh flow
        # starts on retry (safe). Reverse order would risk double-save.
        await state.clear()
        await config.on_save(ctx)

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
        await state.update_data(
            normalized_ru=text_raw,
            normalized_uz=text_raw,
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
        FlowStepCb.filter(F.step == FlowStepAction.SAVE),
    )
    async def _on_save_manual(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        ctx = SaveContext(
            telegram_id=cb.from_user.id,
            entity_id=int(data[config.entity_id_key]),
            thread_id=int(data["entry_thread_id"]),
            entry_msg_id=int(data["entry_msg_id"]),
            reason_ru=str(data["normalized_ru"]),
            reason_uz=str(data["normalized_uz"]),
            original_lang=str(data["source_lang"]),
            normalized_by_llm=False,
        )
        # PM-S3-4: clear BEFORE on_save.
        await state.clear()
        await config.on_save(ctx)

    @router.callback_query(
        config.state("waiting_manual_confirm"),
        FlowStepCb.filter(F.step == FlowStepAction.EDIT),
    )
    async def _on_manual_edit_back(cb: CallbackQuery, state: FSMContext) -> None:
        # Same as waiting_confirm EDIT -> switch to waiting_manual.
        await _on_edit_to_manual(cb, state)

    @router.callback_query(FlowStepCb.filter(F.step == FlowStepAction.CANCEL))
    async def _on_cancel(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        data = await state.get_data()
        thread_id = int(data.get("entry_thread_id", 0))
        msg_id = int(data.get("entry_msg_id", 0))
        entity_id = int(data.get(config.entity_id_key, 0))
        # PM-S4-3: preserve FSM data on cancel -- consumer's cancel_to may
        # re-render a sub-card that needs `contact_id` from FSM data.
        await state.set_state(None)
        logger.info(
            "pipeline_flow_cancelled",
            flow_type=router.name,
            telegram_id=cb.from_user.id,
            contact_id=entity_id,
        )
        await config.cancel_to(
            cb.bot,
            cb.from_user.id,
            thread_id,
            entity_id,
            msg_id,
        )

    return router
