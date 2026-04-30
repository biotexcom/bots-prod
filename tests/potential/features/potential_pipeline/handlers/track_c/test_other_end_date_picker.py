"""Stage 2 (calendar pick) tests: save path + stale-guard + session-expired."""

from __future__ import annotations

from datetime import date, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from potential.features.potential_pipeline.handlers.track_c import (
    other_end_date_picker,
)
from potential.features.potential_pipeline.handlers.track_c.other_end_date_picker import (  # noqa: E501
    create_other_end_date_picker_router,
    handle_stage2_calendar_step,
)
from potential.features.potential_pipeline.handlers.track_c.states import (
    OtherFlowSG,
)
from potential.models.enums import CardMode


def test_router_has_calendar_and_cancel_handlers() -> None:
    parent = create_other_end_date_picker_router()
    own = parent.callback_query.handlers
    assert len(own) == 2


async def _fsm_with_data(**data: object) -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=99, user_id=99, thread_id=0)
    fsm = FSMContext(storage=storage, key=key)
    if data:
        await fsm.update_data(data=data)
    await fsm.set_state(OtherFlowSG.waiting_end_date)
    return fsm


def _callback() -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 99
    cb.bot = MagicMock()
    cb.message.message_id = 555
    return cb


def _callback_answer() -> MagicMock:
    ca = MagicMock()
    ca.text = None
    return ca


def _settings() -> MagicMock:
    s = MagicMock()
    s.call.webapp_url = ""
    return s


def _card(mode: CardMode = CardMode.NORMAL) -> MagicMock:
    card = MagicMock()
    card.mode = mode
    card.contact = MagicMock(id=42, name="X")
    return card


@pytest.fixture
def _patch_calendar(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    """Patch build_calendar so we control selected/chosen without ui."""
    cal = MagicMock()
    process_selection_mock = AsyncMock(
        return_value=(True, datetime(2026, 5, 15, 12, 0)),
    )
    cal.process_selection = process_selection_mock
    monkeypatch.setattr(
        other_end_date_picker,
        "build_calendar",
        lambda lang: cal,
    )
    return process_selection_mock


@pytest.fixture
def _patch_render(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Patch fire_and_forget_card_render to track calls."""
    render_mock = MagicMock()
    monkeypatch.setattr(
        other_end_date_picker,
        "fire_and_forget_card_render",
        render_mock,
    )
    return render_mock


async def test_stage2_save_writes_event_with_correct_args(
    _patch_calendar: AsyncMock,
    _patch_render: MagicMock,
) -> None:
    cb = _callback()
    state = await _fsm_with_data(
        contact_id=42,
        entry_msg_id=555,
        description_ru="Кредит",
        description_uz="Kredit",
        description_lang="ru",
        description_normalized=True,
    )
    callback_answer = _callback_answer()
    saver = AsyncMock()
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=_card())

    await handle_stage2_calendar_step(
        cb,
        MagicMock(),  # callback_data (SimpleCalendarCallback)
        callback_answer,
        state,
        saver=saver,
        card_fetcher=card_fetcher,
        bot=MagicMock(),
        settings=_settings(),
    )

    saver.save_waiting_other.assert_awaited_once_with(
        contact_id=42,
        telegram_id=99,
        description_ru="Кредит",
        description_uz="Kredit",
        original_lang="ru",
        normalized_by_llm=True,
        end_date=date(2026, 5, 15),
        full_ru="Кредит",
        full_uz="Kredit",
    )
    # FSM cleared after save.
    assert await state.get_state() is None
    assert callback_answer.text is None


async def test_stage2_navigation_click_does_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cb = _callback()
    state = await _fsm_with_data(
        contact_id=42,
        entry_msg_id=555,
        description_ru="X",
        description_uz="X",
        description_lang="ru",
        description_normalized=False,
    )
    cal = MagicMock()
    cal.process_selection = AsyncMock(return_value=(False, None))
    monkeypatch.setattr(
        other_end_date_picker,
        "build_calendar",
        lambda lang: cal,
    )

    saver = AsyncMock()
    card_fetcher = AsyncMock()

    await handle_stage2_calendar_step(
        cb,
        MagicMock(),
        _callback_answer(),
        state,
        saver=saver,
        card_fetcher=card_fetcher,
        bot=MagicMock(),
        settings=_settings(),
    )

    saver.save_waiting_other.assert_not_called()
    card_fetcher.fetch_card.assert_not_called()
    # State preserved (navigation, not commit).
    assert await state.get_state() == OtherFlowSG.waiting_end_date.state


async def test_stage2_stale_card_guard_pops_and_does_not_save(
    _patch_calendar: AsyncMock,
    _patch_render: MagicMock,
) -> None:
    cb = _callback()
    state = await _fsm_with_data(
        contact_id=42,
        entry_msg_id=555,
        description_ru="X",
        description_uz="X",
        description_lang="ru",
        description_normalized=False,
    )
    callback_answer = _callback_answer()
    saver = AsyncMock()
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=_card(mode=CardMode.REJECTED))

    await handle_stage2_calendar_step(
        cb,
        MagicMock(),
        callback_answer,
        state,
        saver=saver,
        card_fetcher=card_fetcher,
        bot=MagicMock(),
        settings=_settings(),
    )

    saver.save_waiting_other.assert_not_called()
    assert callback_answer.text is not None
    assert "Статус изменился" in callback_answer.text or "Holat" in callback_answer.text
    # State reset to None on stale-guard.
    assert await state.get_state() is None


async def test_stage2_missing_fsm_keys_pops_session_expired(
    _patch_calendar: AsyncMock,
) -> None:
    cb = _callback()
    # Only contact_id; description_* missing.
    state = await _fsm_with_data(contact_id=42, entry_msg_id=555)
    callback_answer = _callback_answer()
    saver = AsyncMock()
    card_fetcher = AsyncMock()

    await handle_stage2_calendar_step(
        cb,
        MagicMock(),
        callback_answer,
        state,
        saver=saver,
        card_fetcher=card_fetcher,
        bot=MagicMock(),
        settings=_settings(),
    )

    saver.save_waiting_other.assert_not_called()
    card_fetcher.fetch_card.assert_not_called()
    assert callback_answer.text is not None
    assert "Сессия истекла" in callback_answer.text or "Sessiya" in callback_answer.text
    assert await state.get_state() is None
