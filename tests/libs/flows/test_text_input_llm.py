"""TextInputWithLLMFlow — FSM-only contract (S4b).

SAVE and CANCEL handlers move to the consumer; libs/flows registers only
entry + _on_input + _on_edit_to_manual + _on_manual_input + _on_manual_edit_back.

Full FSM cycle is tested via the Track A consumer tests in
`tests/potential/features/potential_pipeline/handlers/track_a/`.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.filters import Filter
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from libs.flows import (
    TextInputLLMConfig,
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


async def test_on_entry_resets_flow_scratch_keys(
    flow_states: type[FlowStates],
    callbacks: FlowTextCallbacks,
) -> None:
    """Entry must clear last_normalized_text / correction_count / cli_msg_ids
    so a prior cancelled flow's scratch (set_state(None) preserves data) cannot
    leak into the next flow and be mistaken for a 'correction' (design §3.3).
    last_normalized_text is the load-bearing one: start_cli_normalization keys
    its first-input-vs-correction branch AND its entry catch-all (SDK memory
    deletion) on it — stale text would skip the clean-slate cleanup and edit
    the OLD flow's note instead of starting a brand-new clinical note."""
    config = _build_config(flow_states, callbacks)
    router = create_text_input_llm_router(config)
    handler = router.callback_query.handlers[0].callback

    state = AsyncMock()
    # Stale data from a previous, cancelled flow:
    state.get_data.return_value = {
        "contact_id": 100,
        "last_normalized_text": "STALE",
        "correction_count": 3,
        "cli_msg_ids": [11, 12],
    }
    state.get_state.return_value = None

    cb = AsyncMock()
    cb.from_user = MagicMock(id=42)
    cb.bot = AsyncMock()
    cb.message = MagicMock(spec=Message)
    cb.message.message_id = 500
    cb.message.message_thread_id = 0

    await handler(cb, state, callback_data=None, dishka_container=None)

    # Find the update_data call that carries the entry/reset payload.
    reset_calls = [
        c
        for c in state.update_data.await_args_list
        if "last_normalized_text" in c.kwargs
    ]
    assert len(reset_calls) == 1
    kwargs = reset_calls[0].kwargs
    assert kwargs["last_normalized_text"] == ""
    assert kwargs["correction_count"] == 0
    assert kwargs["cli_msg_ids"] == []
    # The deleted normalizer_history key must NOT come back (design §3.1).
    assert "normalizer_history" not in kwargs
