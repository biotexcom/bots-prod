from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock

import pytest

from potential.features.potential_pipeline.handlers.track_d.fly_ok_picker import (
    handle_fly_ok_save,
)


async def test_fly_ok_save_calls_mark_flown() -> None:
    marker = AsyncMock()
    marker.mark_flown.return_value = 300
    card_fetcher = AsyncMock()
    card = MagicMock()
    card.coke.coke_event_id = 50
    card_fetcher.fetch_card.return_value = card
    session = AsyncMock()
    session.get_ui_state.return_value = {
        "page": 1,
        "filter": None,
        "opened_contact_id": None,
        "search_query": None,
        "sub_filter": None,
        "current_screen": None,
    }
    list_fetcher = AsyncMock()
    page_data = MagicMock()
    page_data.page = 1
    page_data.rows = (MagicMock(),)
    list_fetcher.fetch_page.return_value = page_data
    callback_answer = MagicMock()

    with pytest.MonkeyPatch.context() as mp:
        mock_render = AsyncMock()
        mp.setattr(
            "potential.features.potential_pipeline.handlers.track_d"
            ".fly_ok_picker.render_list",
            mock_render,
        )
        settings = MagicMock()
        settings.call.webapp_url = "https://example.test"
        await handle_fly_ok_save(
            contact_id=42,
            telegram_id=999,
            flight_date=date(2026, 5, 20),
            entry_msg_id=100,
            marker=marker,
            card_fetcher=card_fetcher,
            bot=MagicMock(),
            session=session,
            list_fetcher=list_fetcher,
            settings=settings,
            main_msg=AsyncMock(),
            callback_answer=callback_answer,
        )
    marker.mark_flown.assert_called_once_with(
        contact_id=42,
        telegram_id=999,
        flight_date=date(2026, 5, 20),
        previous_coke_event_id=50,
    )
    session.save_ui_state.assert_called_once()
    mock_render.assert_called_once()
