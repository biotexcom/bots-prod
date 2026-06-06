"""obzvon_locked toast + fire_and_forget recompute helper (Task 8)."""

from __future__ import annotations

from unittest.mock import AsyncMock

from call_bot.features.trainee.gate_recompute import (
    drain_pending_recomputes,
    fire_and_forget_recompute,
)
from call_bot.features.trainee.templates import BatchListTemplates
from libs.i18n import _lang_var


async def test_fire_and_forget_calls_recompute() -> None:
    gate = AsyncMock()
    fire_and_forget_recompute(gate, 99)
    await drain_pending_recomputes()
    gate.recompute.assert_awaited_once_with(99)


def test_obzvon_locked_toast_bilingual() -> None:
    _lang_var.set("uz")
    assert "Potensial" in BatchListTemplates.obzvon_locked()
    _lang_var.set("ru")
    assert "Потенциальных" in BatchListTemplates.obzvon_locked()
