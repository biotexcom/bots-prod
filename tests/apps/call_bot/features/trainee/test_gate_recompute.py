"""obzvon_locked toast + fire_and_forget recompute helper (Task 8) + rerender."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock

import pytest

from apps.call_bot.features.trainee.gate_recompute import (
    drain_pending_recomputes,
    fire_and_forget_recompute,
)
from apps.call_bot.features.trainee.templates import BatchListTemplates
from apps.call_bot.services.lock_sweep import make_obzvon_rerender
from libs.core.config import Settings
from libs.core.i18n import _lang_var


def _fake_session(
    *,
    main_msg_id: int | None,
    tab: str,
    contact: int | None,
    batch: list[int],
) -> AsyncMock:
    s = AsyncMock()
    s.get_main_msg_id.return_value = main_msg_id
    s.get_active_tab.return_value = tab
    s.get_current_contact_id.return_value = contact
    s.get_batch.return_value = batch
    s.get_batch_ad_fresh.return_value = []
    return s


def _fake_call_state() -> AsyncMock:
    cs = AsyncMock()
    cs.get_batch_states.return_value = {}
    return cs


def _fake_settings() -> Settings:
    return cast(Settings, SimpleNamespace(call=SimpleNamespace(webapp_url="")))


async def test_fire_and_forget_calls_recompute() -> None:
    gate = AsyncMock()
    fire_and_forget_recompute(gate, 99)
    await drain_pending_recomputes()
    gate.recompute.assert_awaited_once_with(99)


async def test_fire_and_forget_with_rerender_repaints_on_flip() -> None:
    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = True
    gate.recompute.return_value = False
    rerender = AsyncMock()
    fire_and_forget_recompute(gate, 99, rerender)
    await drain_pending_recomputes()
    rerender.assert_awaited_once_with(99, False)


async def test_fire_and_forget_without_rerender_only_recomputes() -> None:
    gate = AsyncMock()
    fire_and_forget_recompute(gate, 99)  # pipeline-entry callers
    await drain_pending_recomputes()
    gate.recompute.assert_awaited_once_with(99)


async def test_make_obzvon_rerender_renders_only_on_list(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rendered: list[int] = []

    async def fake_render(
        bot: Any, tid: int, batch: Any, states: Any, msg_id: Any, **kw: Any
    ) -> None:
        rendered.append(tid)

    monkeypatch.setattr(
        "apps.call_bot.services.lock_sweep.render_batch_list", fake_render
    )
    on_list = _fake_session(main_msg_id=10, tab="obzvon", contact=None, batch=[1])
    rerender = make_obzvon_rerender(
        bot=AsyncMock(),
        session=on_list,
        call_state=_fake_call_state(),
        settings=_fake_settings(),
    )
    await rerender(7, True)
    assert rendered == [7]  # on the obzvon list → render

    rendered.clear()
    on_card = _fake_session(main_msg_id=10, tab="obzvon", contact=99, batch=[1])
    rerender2 = make_obzvon_rerender(
        bot=AsyncMock(),
        session=on_card,
        call_state=_fake_call_state(),
        settings=_fake_settings(),
    )
    await rerender2(7, True)
    assert rendered == []  # card open → guard skips


def test_obzvon_locked_ru() -> None:
    assert BatchListTemplates.obzvon_locked() == (
        "⚠️ В Потенциальных есть девушки без задачи. "
        "Назначь действие — и обзвон разблокируется"
    )


def test_obzvon_locked_uz() -> None:
    _lang_var.set("uz")
    try:
        assert BatchListTemplates.obzvon_locked() == (
            "⚠️ Potensiallarda vazifasiz qizlar bor. "
            "Harakat tayinlang — qo'ng'iroq ochiladi"
        )
    finally:
        _lang_var.set("ru")
