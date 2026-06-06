"""Nightly obzvon-lock sweep body: per-trainee isolation + changed re-render."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock

import main
from call_bot.services.lock_sweep import run_lock_sweep
from libs.common.timezone import TASHKENT


async def test_sweep_recomputes_every_trainee_and_isolates_failures() -> None:
    gate = AsyncMock()
    gate.recompute.side_effect = [True, ConnectionError("x"), False]  # middle fails
    rerender = AsyncMock()
    summary = await run_lock_sweep(trainee_ids=[1, 2, 3], gate=gate, rerender=rerender)
    assert gate.recompute.await_count == 3  # #2 failure did NOT abort the sweep
    assert summary.errors == 1
    assert summary.locked_count == 1
    assert summary.trainees == 3


async def test_sweep_rerenders_with_locked_flag() -> None:
    gate = AsyncMock()
    gate.recompute.return_value = True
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
