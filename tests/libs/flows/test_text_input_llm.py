"""TextInputWithLLMFlow — FSM-only contract (S4b).

SAVE and CANCEL handlers move to the consumer; libs/flows registers only
entry + _on_input + _on_edit_to_manual + _on_manual_input + _on_manual_edit_back.

Full FSM cycle is tested via the Track A consumer tests in
`tests/potential/features/potential_pipeline/handlers/track_a/`.
"""

from __future__ import annotations

import pytest
from aiogram import Dispatcher
from aiogram.filters import Filter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.base import StorageKey
from aiogram.types import CallbackQuery, User

from libs.flows import (
    SaveContext,
    TextInputLLMConfig,
    build_save_context,
    create_text_input_llm_router,
)
from tests.libs.flows.conftest import FlowStates, FlowTextCallbacks


class _EntryFilter(Filter):
    async def __call__(self, cb: CallbackQuery) -> bool:
        return (cb.data or "").startswith("flow_entry:")


def _build_config(
    states: type[FlowStates],
    cb: FlowTextCallbacks,
) -> TextInputLLMConfig:
    return TextInputLLMConfig(
        states=states,
        entry_filter=_EntryFilter(),
        prompt_text=cb.prompt_text,
        confirm_text=cb.confirm_text,
        manual_prompt_text=cb.manual_prompt_text,
        llm_failed_text=cb.llm_failed_text,
        btn_save_label="✅ Сохранить",
        btn_edit_label="✏️ Исправить",
        btn_cancel_label="◀ Отмена",
    )


# --- Config validation -----------------------------------------------------


class _MissingStates(StatesGroup):
    waiting_input = State()
    # missing the other 3 required members


def test_config_rejects_incomplete_states_group(
    callbacks: FlowTextCallbacks,
) -> None:
    with pytest.raises(ValueError, match="missing required members"):
        TextInputLLMConfig(
            states=_MissingStates,
            entry_filter=_EntryFilter(),
            prompt_text=callbacks.prompt_text,
            confirm_text=callbacks.confirm_text,
            manual_prompt_text=callbacks.manual_prompt_text,
            llm_failed_text=callbacks.llm_failed_text,
            btn_save_label="",
            btn_edit_label="",
            btn_cancel_label="",
        )


def test_config_entity_id_key_defaults_to_contact_id(
    flow_states: type[FlowStates],
    callbacks: FlowTextCallbacks,
) -> None:
    cfg = _build_config(flow_states, callbacks)
    assert cfg.entity_id_key == "contact_id"


# --- Regression guard (S4b contract) ---------------------------------------


def test_router_registers_no_save_or_cancel_handlers(
    flow_states: type[FlowStates],
    callbacks: FlowTextCallbacks,
) -> None:
    """S4b contract: libs/flows registers FSM transitions only.

    SAVE and CANCEL live with the consumer (see .claude/rules/handlers.md §37).
    If this test fails, someone re-added a SAVE/CANCEL handler in libs/flows —
    remove it and keep business logic in the consumer's @inject handler.

    Expected callback handlers registered by the constructor:
      1. entry_filter -> _on_entry
      2. waiting_confirm + EDIT -> _on_edit_to_manual
      3. waiting_manual_confirm + EDIT -> _on_manual_edit_back
    SAVE and CANCEL handlers are absent.
    """
    config = _build_config(flow_states, callbacks)
    router = create_text_input_llm_router(config)
    assert len(router.callback_query.handlers) == 3


# --- build_save_context ---------------------------------------------------


def test_build_save_context_is_public() -> None:
    assert callable(build_save_context)


async def test_build_save_context_reads_fsm_data(dp: Dispatcher) -> None:
    """build_save_context unpacks FSM data into a SaveContext."""
    key = StorageKey(bot_id=1, chat_id=42, user_id=42)
    state = FSMContext(storage=dp.storage, key=key)
    await state.update_data(
        contact_id=7,
        entry_thread_id=3,
        entry_msg_id=100,
        normalized_ru="привет",
        normalized_uz="salom",
        source_lang="ru",
        normalized_by_llm=True,
    )

    cb = CallbackQuery.model_construct(
        id="x",
        from_user=User(id=42, is_bot=False, first_name="T"),
        chat_instance="ci",
        data="trigger",
    )
    ctx = await build_save_context(cb, state)
    assert ctx == SaveContext(
        telegram_id=42,
        entity_id=7,
        thread_id=3,
        entry_msg_id=100,
        reason_ru="привет",
        reason_uz="salom",
        original_lang="ru",
        normalized_by_llm=True,
        short_ru="привет",
        short_uz="salom",
        full_ru="привет",
        full_uz="salom",
    )


async def test_build_save_context_missing_fsm_data_raises_key_error(
    dp: Dispatcher,
) -> None:
    """Empty FSM data -> KeyError (programmer contract: consumer must guard)."""
    key = StorageKey(bot_id=1, chat_id=42, user_id=42)
    state = FSMContext(storage=dp.storage, key=key)
    cb = CallbackQuery.model_construct(
        id="x",
        from_user=User(id=42, is_bot=False, first_name="T"),
        chat_instance="ci",
        data="trigger",
    )
    with pytest.raises(KeyError):
        await build_save_context(cb, state)


async def test_build_save_context_custom_entity_id_key(dp: Dispatcher) -> None:
    """entity_id_key parameter allows different FSM key name per flow."""
    key = StorageKey(bot_id=1, chat_id=42, user_id=42)
    state = FSMContext(storage=dp.storage, key=key)
    await state.update_data(
        girl_id=99,
        entry_thread_id=3,
        entry_msg_id=100,
        normalized_ru="x",
        normalized_uz="x",
        source_lang="ru",
        normalized_by_llm=False,
    )
    cb = CallbackQuery.model_construct(
        id="x",
        from_user=User(id=42, is_bot=False, first_name="T"),
        chat_instance="ci",
        data="trigger",
    )
    ctx = await build_save_context(cb, state, entity_id_key="girl_id")
    assert ctx.entity_id == 99


# --- Phase S11: llm_method strategy + manual-edit clamp -------------------


def test_config_default_llm_method_is_bilingual(
    flow_states: type[FlowStates],
    callbacks: FlowTextCallbacks,
) -> None:
    cfg = _build_config(flow_states, callbacks)
    assert cfg.llm_method == "bilingual"


def test_config_accepts_llm_method_short(
    flow_states: type[FlowStates],
    callbacks: FlowTextCallbacks,
) -> None:
    cfg = TextInputLLMConfig(
        states=flow_states,
        entry_filter=_EntryFilter(),
        prompt_text=callbacks.prompt_text,
        confirm_text=callbacks.confirm_text,
        manual_prompt_text=callbacks.manual_prompt_text,
        llm_failed_text=callbacks.llm_failed_text,
        btn_save_label="",
        btn_edit_label="",
        btn_cancel_label="",
        llm_method="short",
    )
    assert cfg.llm_method == "short"
