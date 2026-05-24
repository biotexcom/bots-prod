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
