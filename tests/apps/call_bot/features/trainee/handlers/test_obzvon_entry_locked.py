"""Obzvon entry reads cached lock → renders locked + self-heals (Task 9)."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

import apps.call_bot.features.trainee.handlers.batch as batch_mod
from apps.call_bot.features.trainee.gate_recompute import drain_pending_recomputes
from apps.call_bot.features.trainee.handlers.batch import handle_on_back
from apps.call_bot.models.call_state import ContactState


async def test_back_renders_locked_when_gate_locked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    def fake_ff(*_a: object, **k: object) -> None:
        captured["locked"] = k.get("locked")

    monkeypatch.setattr(batch_mod, "fire_and_forget_batch_render", fake_ff)

    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = True
    session = AsyncMock()
    session.get_batch.return_value = [11]
    session.get_main_msg_id.return_value = 50
    session.get_batch_ad_fresh.return_value = set()
    call_state = AsyncMock()
    call_state.get_batch_states.return_value = {11: ContactState()}
    settings = AsyncMock()
    settings.call.webapp_url = "http://x"

    await handle_on_back(
        bot=AsyncMock(),
        telegram_id=1,
        trainee_session=session,
        call_state=call_state,
        main_msg=AsyncMock(),
        settings=settings,
        gate=gate,
    )

    assert captured["locked"] is True
    await drain_pending_recomputes()
    gate.recompute.assert_awaited_once_with(1)


async def test_back_renders_unlocked_when_gate_clean(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    def fake_ff(*_a: object, **k: object) -> None:
        captured["locked"] = k.get("locked")

    monkeypatch.setattr(batch_mod, "fire_and_forget_batch_render", fake_ff)

    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = False
    session = AsyncMock()
    session.get_batch.return_value = [11]
    session.get_main_msg_id.return_value = 50
    session.get_batch_ad_fresh.return_value = set()
    call_state = AsyncMock()
    call_state.get_batch_states.return_value = {11: ContactState()}
    settings = AsyncMock()
    settings.call.webapp_url = "http://x"

    await handle_on_back(
        bot=AsyncMock(),
        telegram_id=1,
        trainee_session=session,
        call_state=call_state,
        main_msg=AsyncMock(),
        settings=settings,
        gate=gate,
    )

    assert captured["locked"] is False
    await drain_pending_recomputes()
