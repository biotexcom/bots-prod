"""S22c §17 — BACK_TO_LIST preserves search_query in UI state."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from potential.features.potential_pipeline.callbacks import CardAction, PotCard
from potential.features.potential_pipeline.handlers.card import (
    handle_pot_card_action,
)


def _settings() -> MagicMock:
    s = MagicMock()
    s.call.webapp_url = "https://example.test"
    return s


class TestBackToListPreservesSearch:
    async def test_search_query_passed_to_fetch_page(self) -> None:
        callback = AsyncMock()
        callback.from_user.id = 123
        callback.bot = MagicMock()
        callback_data = PotCard(action=CardAction.BACK_TO_LIST)

        session = AsyncMock()
        session.get_handler_state.return_value = (
            999,
            {
                "page": 1,
                "filter": None,
                "opened_contact_id": 42,
                "search_query": "мама",
                "sub_filter": None,
            },
        )

        list_fetcher = AsyncMock()
        list_fetcher.fetch_page.return_value = MagicMock(
            page=1,
            rows=(),
            total_pages=0,
            total=0,
            filter=None,
            counts={},
            search_query="мама",
        )

        state = AsyncMock()
        callback_answer = MagicMock()

        await handle_pot_card_action(
            callback,
            callback_data,
            callback_answer,
            state,
            session=session,
            list_fetcher=list_fetcher,
            card_fetcher=AsyncMock(),
            program_type_setter=AsyncMock(),
            settings=_settings(),
        )

        list_fetcher.fetch_page.assert_called_once()
        call_kwargs = list_fetcher.fetch_page.call_args
        assert call_kwargs.kwargs.get("search_query") == "мама" or (
            len(call_kwargs.args) > 0 and "мама" in str(call_kwargs)
        )

    async def test_search_query_saved_back_to_ui_state(self) -> None:
        callback = AsyncMock()
        callback.from_user.id = 123
        callback.bot = MagicMock()
        callback_data = PotCard(action=CardAction.BACK_TO_LIST)

        session = AsyncMock()
        session.get_handler_state.return_value = (
            999,
            {
                "page": 1,
                "filter": None,
                "opened_contact_id": 42,
                "search_query": "мама",
                "sub_filter": None,
            },
        )

        list_fetcher = AsyncMock()
        list_fetcher.fetch_page.return_value = MagicMock(
            page=1,
            rows=(),
            total_pages=0,
            total=0,
            filter=None,
            counts={},
            search_query="мама",
        )

        state = AsyncMock()
        callback_answer = MagicMock()

        await handle_pot_card_action(
            callback,
            callback_data,
            callback_answer,
            state,
            session=session,
            list_fetcher=list_fetcher,
            card_fetcher=AsyncMock(),
            program_type_setter=AsyncMock(),
            settings=_settings(),
        )

        session.save_ui_state.assert_called_once()
        save_kwargs = session.save_ui_state.call_args.kwargs
        assert save_kwargs.get("search_query") == "мама"
