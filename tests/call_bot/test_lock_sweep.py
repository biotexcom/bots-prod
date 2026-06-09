"""Nightly obzvon-lock sweep body: per-trainee isolation + changed re-render."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock

import main
from call_bot.services.lock_sweep import (
    obzvon_list_rerender_target,
    recompute_and_rerender,
    run_lock_sweep,
)
from libs.common.timezone import TASHKENT


def _session(*, main_msg_id, active_tab="obzvon", current_contact_id=None) -> AsyncMock:
    s = AsyncMock()
    s.get_main_msg_id.return_value = main_msg_id
    s.get_active_tab.return_value = active_tab
    s.get_current_contact_id.return_value = current_contact_id
    return s


async def test_rerender_target_on_obzvon_list_returns_main_msg() -> None:
    target = await obzvon_list_rerender_target(_session(main_msg_id=555), 7)
    assert target == 555  # live main msg + obzvon tab + no card → render


async def test_rerender_target_no_main_msg_is_none() -> None:
    target = await obzvon_list_rerender_target(_session(main_msg_id=None), 7)
    assert target is None  # nothing to edit


async def test_rerender_target_wrong_tab_is_none() -> None:
    session = _session(main_msg_id=555, active_tab="potential")
    assert await obzvon_list_rerender_target(session, 7) is None  # don't clobber tab


async def test_rerender_target_card_open_is_none() -> None:
    session = _session(main_msg_id=555, current_contact_id=42)
    assert await obzvon_list_rerender_target(session, 7) is None  # don't clobber card


async def test_sweep_recomputes_every_trainee_and_isolates_failures() -> None:
    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = False  # previous unlocked → each result flips
    gate.recompute.side_effect = [True, ConnectionError("x"), False]  # middle fails
    rerender = AsyncMock()
    summary = await run_lock_sweep(trainee_ids=[1, 2, 3], gate=gate, rerender=rerender)
    assert gate.recompute.await_count == 3  # #2 failure did NOT abort the sweep
    assert summary.errors == 1
    assert summary.locked_count == 1
    assert summary.trainees == 3


async def test_recompute_and_rerender_repaints_on_flip() -> None:
    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = True   # previous = locked
    gate.recompute.return_value = False         # new = unlocked → FLIP
    rerender = AsyncMock()
    new = await recompute_and_rerender(7, gate=gate, rerender=rerender)
    assert new is False
    rerender.assert_awaited_once_with(7, False)


async def test_recompute_and_rerender_no_edit_when_unchanged() -> None:
    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = True
    gate.recompute.return_value = True          # new == previous → NO flip
    rerender = AsyncMock()
    new = await recompute_and_rerender(7, gate=gate, rerender=rerender)
    assert new is True
    rerender.assert_not_awaited()


async def test_sweep_rerenders_with_locked_flag() -> None:
    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = False   # previous = unlocked
    gate.recompute.return_value = True           # new = locked → flip
    rerender = AsyncMock()
    await run_lock_sweep(trainee_ids=[1], gate=gate, rerender=rerender)
    rerender.assert_awaited_once_with(1, True)


async def test_sweep_empty_trainee_list() -> None:
    gate = AsyncMock()
    rerender = AsyncMock()
    summary = await run_lock_sweep(trainee_ids=[], gate=gate, rerender=rerender)
    assert summary == type(summary)(trainees=0, locked_count=0, errors=0)
    gate.recompute.assert_not_called()


def test_seconds_until_tashkent_midnight(monkeypatch) -> None:
    # 23:00 Tashkent → next midnight is 1 hour away.
    fixed = datetime(2026, 6, 6, 23, 0, 0, tzinfo=TASHKENT)
    monkeypatch.setattr(main, "now_tashkent", lambda: fixed)
    assert main._seconds_until_tashkent_midnight() == 3600.0


def test_seconds_until_tashkent_midnight_just_after_midnight(monkeypatch) -> None:
    # 00:00:01 → almost a full day until the next midnight.
    fixed = datetime(2026, 6, 6, 0, 0, 1, tzinfo=TASHKENT)
    monkeypatch.setattr(main, "now_tashkent", lambda: fixed)
    assert main._seconds_until_tashkent_midnight() == 24 * 3600 - 1
