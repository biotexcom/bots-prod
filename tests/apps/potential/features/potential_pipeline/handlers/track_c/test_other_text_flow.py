"""other_text_flow router structure + enter_other_flow helper tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from apps.potential.features.potential_pipeline.handlers.track_c.other_text_flow import (  # noqa: E501
    create_other_text_flow_router,
    enter_other_flow,
)
from apps.potential.features.potential_pipeline.handlers.track_c.states import (
    OtherFlowSG,
)


async def _fsm() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=99, user_id=99, thread_id=0)
    return FSMContext(storage=storage, key=key)


def _callback() -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 99
    cb.bot = MagicMock()
    cb.message.message_id = 555
    cb.message.message_thread_id = 0
    return cb


def test_router_has_expected_handlers() -> None:
    """S56: confirm + cancel + calendar_step + stage2_cancel = 4."""
    parent = create_other_text_flow_router()
    own = parent.callback_query.handlers
    assert len(own) == 4
    sub_routers = parent.sub_routers
    assert len(sub_routers) == 1
    sub_handlers = sub_routers[0].callback_query.handlers
    assert len(sub_handlers) == 1


def test_stage2_calendar_handler_registered() -> None:
    """Stage 2 calendar save handler is registered on parent router."""
    parent = create_other_text_flow_router()
    names = [h.callback.__name__ for h in parent.callback_query.handlers]
    assert "stage2_calendar_step" in names


def test_stage2_cancel_handler_registered() -> None:
    """Stage 2 cancel handler is registered on parent router."""
    parent = create_other_text_flow_router()
    names = [h.callback.__name__ for h in parent.callback_query.handlers]
    assert "stage2_cancel" in names


def test_other_flow_states_group_three_states() -> None:
    names = {s.split(":")[-1] for s in OtherFlowSG.__state_names__}
    assert names == {
        "waiting_input",
        "waiting_normalizing",
        "waiting_llm_review",
        "waiting_end_date",
    }


async def test_enter_other_flow_writes_fsm_data(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cb = _callback()
    state = await _fsm()

    from apps.potential.features.potential_pipeline.handlers.track_c import (
        other_text_flow,
    )

    edit_mock = AsyncMock()
    monkeypatch.setattr(other_text_flow, "edit_message", edit_mock)

    await enter_other_flow(cb, state, contact_id=42)

    data = await state.get_data()
    assert data["contact_id"] == 42
    assert data["entry_thread_id"] == 0
    assert data["entry_msg_id"] == 555

    current = await state.get_state()
    assert current == OtherFlowSG.waiting_input.state

    edit_mock.assert_awaited_once()


async def test_enter_other_flow_emits_cancel_only_keyboard(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cb = _callback()
    state = await _fsm()

    from apps.potential.features.potential_pipeline.handlers.track_c import (
        other_text_flow,
    )

    edit_mock = AsyncMock()
    monkeypatch.setattr(other_text_flow, "edit_message", edit_mock)

    await enter_other_flow(cb, state, contact_id=42)

    # Verify the keyboard passed to edit_message has exactly one row, one button,
    # whose callback_data is the FlowStepCb CANCEL.
    await_args = edit_mock.await_args
    assert await_args is not None
    kb = await_args.kwargs["reply_markup"]
    assert len(kb.inline_keyboard) == 1
    row = kb.inline_keyboard[0]
    assert len(row) == 1
    btn = row[0]
    # The cancel button packs FlowStepCb(step=CANCEL).
    assert btn.callback_data is not None
    assert btn.callback_data.startswith("fls:")
