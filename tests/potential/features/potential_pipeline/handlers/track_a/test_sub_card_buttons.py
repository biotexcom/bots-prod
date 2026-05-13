"""sub_card_buttons: back handlers + period_started direct action."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch

from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from potential.features.potential_pipeline.handlers.track_a.sub_card_buttons import (
    handle_back_to_main,
    handle_period_started,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import PeriodTrackState


def _callback() -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 99
    cb.bot = MagicMock()
    cb.bot.edit_message_text = AsyncMock()
    cb.message.message_id = 555
    return cb


async def test_back_fetches_and_renders_card() -> None:
    cb = _callback()
    card = MagicMock()
    card.contact = MagicMock(id=42, name="X")
    card.track_a = PeriodTrackState(kind=TrackStateKind.EMPTY)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    callback_data = PeriodSub(action=PeriodSubAction.WAITING_BACK, contact_id=42)

    settings = MagicMock()
    settings.call.webapp_url = "https://example.test"
    await handle_back_to_main(
        cb,
        callback_data,
        card_fetcher=card_fetcher,
        settings=settings,
        log_event="x",
    )
    card_fetcher.fetch_card.assert_awaited_once_with(
        contact_id=42,
        telegram_id=99,
    )


async def test_back_uses_callback_data_contact_id_not_fsm() -> None:
    """Regression PM-S6-0b: BACK reads contact_id from callback_data, not FSM."""
    cb = _callback()
    card = MagicMock()
    card.contact = MagicMock(id=777, name="X")
    card.track_a = PeriodTrackState(kind=TrackStateKind.EMPTY)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    callback_data = PeriodSub(action=PeriodSubAction.COKE_BACK, contact_id=777)
    settings = MagicMock()
    settings.call.webapp_url = "https://example.test"

    await handle_back_to_main(
        cb,
        callback_data,
        card_fetcher=card_fetcher,
        settings=settings,
        log_event="x",
    )
    card_fetcher.fetch_card.assert_awaited_once_with(
        contact_id=777,
        telegram_id=99,
    )


async def test_period_started_calls_completer_and_re_fetches() -> None:
    """S27: Начались calls complete_period_waiting, then re-fetches card."""
    cb = _callback()
    card1 = MagicMock()
    card1.contact = MagicMock(id=42, name="X")
    card1.track_a = PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 5, 13),
        waiting_event_id=7,
    )
    card2 = MagicMock()
    card2.contact = MagicMock(id=42, name="X")
    card2.track_a = PeriodTrackState(
        kind=TrackStateKind.WAITING_COKE,
        period_date=date(2026, 5, 13),
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(side_effect=[card1, card2])
    completer = AsyncMock()
    settings = MagicMock()
    settings.call.webapp_url = "https://example.test"
    callback_data = PeriodSub(
        action=PeriodSubAction.WAITING_START_COKE, contact_id=42,
    )
    with patch(
        "potential.features.potential_pipeline.handlers.track_a"
        ".sub_card_buttons.fire_and_forget_card_render",
    ) as ff:
        await handle_period_started(
            cb,
            callback_data,
            completer=completer,
            card_fetcher=card_fetcher,
            settings=settings,
        )
    completer.complete_period_waiting.assert_awaited_once_with(
        contact_id=42,
        telegram_id=99,
        previous_waiting_event_id=7,
        period_date=date(2026, 5, 13),
    )
    assert card_fetcher.fetch_card.await_count == 2
    ff.assert_called_once()


async def test_period_started_no_waiting_event_returns_silently() -> None:
    """S27: no waiting_event_id → early return, no crash."""
    cb = _callback()
    card = MagicMock()
    card.contact = MagicMock(id=42, name="X")
    card.track_a = PeriodTrackState(
        kind=TrackStateKind.EMPTY,
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    completer = AsyncMock()
    settings = MagicMock()
    settings.call.webapp_url = "https://example.test"
    callback_data = PeriodSub(
        action=PeriodSubAction.WAITING_START_COKE, contact_id=42,
    )
    await handle_period_started(
        cb,
        callback_data,
        completer=completer,
        card_fetcher=card_fetcher,
        settings=settings,
    )
    completer.complete_period_waiting.assert_not_awaited()
