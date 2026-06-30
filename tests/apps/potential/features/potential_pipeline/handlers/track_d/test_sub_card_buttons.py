from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock

from apps.potential.features.potential_pipeline.callbacks import (
    TrackDSub,
    TrackDSubAction,
)
from apps.potential.features.potential_pipeline.handlers.track_d.sub_card_buttons import (  # noqa: E501
    handle_track_d_back,
)


def _make_callback(
    action: TrackDSubAction, contact_id: int = 42
) -> tuple[Any, TrackDSub]:
    cb = MagicMock()
    cb.from_user = MagicMock()
    cb.from_user.id = 999
    cb.bot = MagicMock()
    cb.message = MagicMock()
    cb.message.message_id = 100
    callback_data = TrackDSub(action=action, contact_id=contact_id)
    return cb, callback_data


async def test_dif_back_renders_main_card() -> None:
    cb, cb_data = _make_callback(TrackDSubAction.DIF_BACK)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = MagicMock()

    with MagicMock() as mock_render:
        import pytest

        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(
                "apps.potential.features.potential_pipeline.handlers.track_d"
                ".sub_card_buttons.fire_and_forget_card_render",
                mock_render,
            )
            settings = MagicMock()
            settings.call.webapp_url = "https://example.test"
            await handle_track_d_back(
                cb,
                cb_data,
                card_fetcher=card_fetcher,
                settings=settings,
                log_event="test_back",
            )

    card_fetcher.fetch_card.assert_called_once_with(
        contact_id=42,
        telegram_id=999,
    )
    mock_render.assert_called_once()


async def test_fly_back_renders_main_card() -> None:
    cb, cb_data = _make_callback(TrackDSubAction.FLY_BACK)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = MagicMock()

    import pytest

    with pytest.MonkeyPatch.context() as mp:
        mock_render = MagicMock()
        mp.setattr(
            "apps.potential.features.potential_pipeline.handlers.track_d"
            ".sub_card_buttons.fire_and_forget_card_render",
            mock_render,
        )
        settings = MagicMock()
        settings.call.webapp_url = "https://example.test"
        await handle_track_d_back(
            cb,
            cb_data,
            card_fetcher=card_fetcher,
            settings=settings,
            log_event="test_back",
        )

    card_fetcher.fetch_card.assert_called_once_with(
        contact_id=42,
        telegram_id=999,
    )
    mock_render.assert_called_once()
