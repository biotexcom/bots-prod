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
        btn_cancel_label="◀ Отмена",
    )


# --- Config validation -----------------------------------------------------


class _MissingStates(StatesGroup):
    other = State()


def test_config_rejects_states_group_without_waiting_input(
    callbacks: FlowTextCallbacks,
) -> None:
    with pytest.raises(ValueError, match="waiting_input"):
        TextInputLLMConfig(
            states=_MissingStates,
            entry_filter=_EntryFilter(),
            prompt_text=callbacks.prompt_text,
            btn_cancel_label="",
        )


def test_config_entity_id_key_defaults_to_contact_id(
    flow_states: type[FlowStates],
    callbacks: FlowTextCallbacks,
) -> None:
    cfg = _build_config(flow_states, callbacks)
    assert cfg.entity_id_key == "contact_id"


# --- Regression guard (S4b contract) ---------------------------------------


def test_router_registers_only_entry_handler(
    flow_states: type[FlowStates],
    callbacks: FlowTextCallbacks,
) -> None:
    """Phase S12 one-step contract: libs/flows registers ONLY the entry transition.

    Both SAVE (`@router.message(SG.waiting_input, F.text)`) and CANCEL
    (`FlowStepCb.CANCEL`) live with the consumer.
    """
    config = _build_config(flow_states, callbacks)
    router = create_text_input_llm_router(config)
    assert len(router.callback_query.handlers) == 1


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
        short_ru="привет",
        short_uz="salom",
        full_ru="привет",
        full_uz="salom",
        original_lang="ru",
        normalized_by_llm=True,
        llm_failed=False,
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


async def test_build_save_context_propagates_error_category_from_fsm(
    dp: Dispatcher,
) -> None:
    """S13 sub-scope D — `error_category` flows through FSM data to SaveContext."""
    key = StorageKey(bot_id=1, chat_id=42, user_id=42)
    state = FSMContext(storage=dp.storage, key=key)
    await state.update_data(
        contact_id=7,
        entry_thread_id=3,
        entry_msg_id=100,
        normalized_ru="x",
        normalized_uz="x",
        source_lang="ru",
        normalized_by_llm=False,
        llm_failed=True,
        error_category="system",
    )
    cb = CallbackQuery.model_construct(
        id="x",
        from_user=User(id=42, is_bot=False, first_name="T"),
        chat_instance="ci",
        data="trigger",
    )
    ctx = await build_save_context(cb, state)
    assert ctx.llm_failed is True
    assert ctx.error_category == "system"


async def test_build_save_context_error_category_defaults_none_on_success(
    dp: Dispatcher,
) -> None:
    """Successful flows leave error_category=None even when FSM has no key."""
    key = StorageKey(bot_id=1, chat_id=42, user_id=42)
    state = FSMContext(storage=dp.storage, key=key)
    await state.update_data(
        contact_id=7,
        entry_thread_id=3,
        entry_msg_id=100,
        normalized_ru="x",
        normalized_uz="x",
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
    assert ctx.error_category is None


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
        btn_cancel_label="",
        llm_method="short",
    )
    assert cfg.llm_method == "short"


def test_config_accepts_dynamic_prompt(
    flow_states: type[StatesGroup],
    callbacks: FlowTextCallbacks,
) -> None:
    """Bug 6: TextInputLLMConfig must accept optional dynamic_prompt."""

    async def _fake_dynamic(tid: int, eid: int, container: object) -> str:
        return "dynamic"

    config = TextInputLLMConfig(
        states=flow_states,
        entry_filter=_EntryFilter(),
        prompt_text=callbacks.prompt_text,
        btn_cancel_label="Cancel",
        dynamic_prompt=_fake_dynamic,
    )
    assert config.dynamic_prompt is not None
