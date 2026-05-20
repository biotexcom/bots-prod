"""coke_start_picker: create_coke_start_router + guard behaviour (S4b, S38)."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.handlers.track_a.coke_start_picker import (
    CokeStartPickerSG,
    create_coke_start_router,
    enter_coke_picker,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import TrackStateKind
from potential.models.period_enums import CokeKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)

_MODULE = "potential.features.potential_pipeline.handlers.track_a.coke_start_picker"


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _contact() -> Contact:
    return Contact.model_validate(
        {
            "id": 1,
            "name": "Тест",
            "created_at": datetime(2026, 5, 1),
            "updated_at": datetime(2026, 5, 1),
        }
    )


def _card(*, coke: CokeState | None = None) -> PotentialCardData:
    return PotentialCardData(
        contact=_contact(),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=coke or CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
    )


async def _fsm_with_state() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=99, user_id=99, thread_id=0)
    ctx = FSMContext(storage=storage, key=key)
    await ctx.set_state(CokeStartPickerSG.waiting_date)
    await ctx.update_data(contact_id=42, entry_thread_id=0, entry_msg_id=555)
    return ctx


def _callback() -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 99
    cb.bot = MagicMock()
    cb.bot.edit_message_text = AsyncMock()
    cb.message.message_id = 555
    cb.message.message_thread_id = 0
    return cb


# --- Structural tests (existing, from S4b) ---


def test_router_has_name() -> None:
    router = create_coke_start_router()
    assert router.name == "coke_start_picker"


def test_router_registers_day_select_and_cancel() -> None:
    """S4b: parent router owns day-select + CANCEL via @inject."""
    router = create_coke_start_router()
    assert len(router.callback_query.handlers) == 2


def test_sg_defines_waiting_date() -> None:
    assert hasattr(CokeStartPickerSG, "waiting_date")


# --- S38 Bug 1: guard tests ---


@pytest.mark.parametrize(
    "coke_kind,should_start",
    [
        (CokeKind.EMPTY, True),
        (CokeKind.ACTIVE, False),
        (CokeKind.FINISHED, True),
        (CokeKind.STOPPED, True),
    ],
    ids=["empty_starts", "active_blocked", "finished_starts", "stopped_starts"],
)
@patch(f"{_MODULE}.fire_and_forget_card_render")
@patch(f"{_MODULE}.build_calendar")
async def test_coke_start_guard(
    mock_build_cal: MagicMock,
    mock_render: MagicMock,
    coke_kind: CokeKind,
    should_start: bool,
) -> None:
    """S38: guard blocks only ACTIVE, allows EMPTY/FINISHED/STOPPED."""
    mock_cal = MagicMock()
    mock_cal.process_selection = AsyncMock(
        return_value=(True, datetime(2026, 6, 15)),
    )
    mock_build_cal.return_value = mock_cal

    card = _card(coke=CokeState(kind=coke_kind))
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    starter = AsyncMock()

    router = create_coke_start_router()
    injected = router.callback_query.handlers[0].callback
    handler = getattr(injected, "__dishka_orig_func__")

    cb = MagicMock()
    cb.from_user.id = 99

    await handler(
        cb=cb,
        callback_data=MagicMock(),
        state=await _fsm_with_state(),
        starter=starter,
        card_fetcher=card_fetcher,
        bot=MagicMock(),
        settings=MagicMock(),
    )

    if should_start:
        starter.start_coke.assert_called_once_with(
            contact_id=42,
            telegram_id=99,
            start_date=date(2026, 6, 15),
        )
    else:
        starter.start_coke.assert_not_called()


# --- S38 Bug 2: track_context tests ---


@patch(f"{_MODULE}.edit_message", new_callable=AsyncMock)
@patch(f"{_MODULE}.build_flow_screen_text")
async def test_enter_coke_picker_passes_track_context(
    mock_build_text: MagicMock,
    mock_edit: AsyncMock,
) -> None:
    """S38: enter_coke_picker must pass track_context='coke'."""
    mock_build_text.return_value = "header"
    cb = _callback()
    state = await _fsm_with_state()
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = _card()
    await enter_coke_picker(cb, state, contact_id=42, card_fetcher=card_fetcher)
    mock_build_text.assert_called_once()
    _, kwargs = mock_build_text.call_args
    assert kwargs["track_context"] == "coke"


@patch(f"{_MODULE}.make_flow_screen_builder")
def test_router_screen_builder_has_track_context(
    mock_make: MagicMock,
) -> None:
    """S38: DatePickerConfig.screen_builder must use track_context='coke'."""
    mock_make.return_value = AsyncMock()
    create_coke_start_router()
    mock_make.assert_called_once_with(track_context="coke")
