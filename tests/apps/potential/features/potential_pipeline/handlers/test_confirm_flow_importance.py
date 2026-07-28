"""The FSM stash relay of the brain's materiality flag (fix-6 Post-work).

The test-coverage review broke BOTH hops of `reason_important` — the stage-1
write (`confirm_stage1_to_calendar`) and the stage-2 read
(`stashed_importance`) — and the whole potential suite stayed green: the
brain's judgment could be silently dropped for every compound reschedule.
These pin the relay itself; the per-service payload tests pin the last leg.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

import apps.potential.features.potential_pipeline.handlers.confirm_flow as cf
from apps.potential.features.potential_pipeline.handlers.confirm_flow import (
    CalendarHandoff,
    confirm_stage1_to_calendar,
    stashed_importance,
)
from apps.potential.flows.text_input_cli import CliSaveContext


class _SG(StatesGroup):
    waiting_end_date = State()


def _state() -> FSMContext:
    return FSMContext(
        storage=MemoryStorage(),
        key=StorageKey(bot_id=1, chat_id=1, user_id=1),
    )


def _ctx(important: bool | None) -> CliSaveContext:
    return CliSaveContext(
        telegram_id=1,
        entity_id=42,
        entry_msg_id=10,
        full_ru="перенос по болезни",
        full_uz="kasallik sababli",
        cli_msg_ids=[],
        correction_count=0,
        duration_sec=0.1,
        important=important,
    )


@pytest.mark.parametrize("important", [True, False, None])
async def test_the_flag_survives_the_stage1_to_stage2_handoff(
    monkeypatch: pytest.MonkeyPatch, important: bool | None
) -> None:
    # Stage 1 writes, stage 2 reads — ONE round trip through the real FSM
    # store kills a dropped write, a typo'd key, and a reader/writer drift.
    state = _state()
    monkeypatch.setattr(
        cf, "handle_confirm_callback", AsyncMock(return_value=_ctx(important))
    )
    monkeypatch.setattr(cf, "show_stage2_calendar", AsyncMock(return_value=None))
    handoff = CalendarHandoff(
        next_state=_SG.waiting_end_date,
        track_context=AsyncMock(),
        title_text="t",
        stash_ru_key="full_ru",
        stash_uz_key="full_uz",
    )
    await confirm_stage1_to_calendar(
        AsyncMock(), state, AsyncMock(), AsyncMock(), AsyncMock(), handoff
    )
    data = await state.get_data()
    assert stashed_importance(data) is important
    assert data["full_ru"] == "перенос по болезни"


def test_stashed_importance_reads_exactly_the_stage1_key() -> None:
    absent: dict[str, Any] = {}
    assert stashed_importance(absent) is None
    assert stashed_importance({"reason_important": True}) is True
    assert stashed_importance({"reason_important": False}) is False
