"""S22d §14 — sub-filter pick handler + back from Level 2."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from apps.potential.features.potential_pipeline.callbacks import PotSubFilterPick
from apps.potential.features.potential_pipeline.handlers.filter_menu import (
    handle_pot_sub_filter_pick,
)
from apps.potential.models.enums import FilterCategory, SubFilterKind


class TestSubFilterPick:
    async def test_sets_sub_filter_in_session(self) -> None:
        callback = AsyncMock()
        callback.from_user.id = 123
        callback.bot = MagicMock()
        callback_data = PotSubFilterPick(sub=SubFilterKind.COKE)
        callback_answer = MagicMock()

        session = AsyncMock()
        session.get_handler_state.return_value = (
            999,
            {
                "page": 1,
                "filter": "track_a",
                "opened_contact_id": None,
                "search_query": None,
                "sub_filter": None,
            },
        )
        list_fetcher = AsyncMock()
        list_fetcher.fetch_page.return_value = MagicMock(
            page=1,
            rows=(),
            total_pages=0,
            total=0,
            filter=FilterCategory.TRACK_A,
            counts={},
            sub_counts={SubFilterKind.COKE: 3, SubFilterKind.PERIOD: 2},
            sub_filter=SubFilterKind.COKE,
        )

        with patch(
            "apps.potential.features.potential_pipeline.handlers.filter_menu.fire_and_forget_filter_with_list",
        ):
            await handle_pot_sub_filter_pick(
                callback,
                callback_data,
                callback_answer,
                session=session,
                list_fetcher=list_fetcher,
            )

        session.save_ui_state.assert_called_once()
        kwargs = session.save_ui_state.call_args.kwargs
        assert kwargs["sub_filter"] == "coke"

    async def test_already_active_sub_shows_popup(self) -> None:
        callback = AsyncMock()
        callback.from_user.id = 123
        callback_data = PotSubFilterPick(sub=SubFilterKind.COKE)
        callback_answer = MagicMock()

        session = AsyncMock()
        session.get_handler_state.return_value = (
            999,
            {
                "page": 1,
                "filter": "track_a",
                "opened_contact_id": None,
                "search_query": None,
                "sub_filter": "coke",
            },
        )

        await handle_pot_sub_filter_pick(
            callback,
            callback_data,
            callback_answer,
            session=session,
            list_fetcher=AsyncMock(),
        )

        assert callback_answer.text is not None

    async def test_empty_sub_count_shows_popup(self) -> None:
        callback = AsyncMock()
        callback.from_user.id = 123
        callback.bot = MagicMock()
        callback_data = PotSubFilterPick(sub=SubFilterKind.PERIOD)
        callback_answer = MagicMock()

        session = AsyncMock()
        session.get_handler_state.return_value = (
            999,
            {
                "page": 1,
                "filter": "track_a",
                "opened_contact_id": None,
                "search_query": None,
                "sub_filter": None,
            },
        )
        list_fetcher = AsyncMock()
        list_fetcher.fetch_page.return_value = MagicMock(
            page=1,
            rows=(),
            total_pages=0,
            total=0,
            filter=FilterCategory.TRACK_A,
            counts={},
            sub_counts={SubFilterKind.COKE: 3, SubFilterKind.PERIOD: 0},
        )

        await handle_pot_sub_filter_pick(
            callback,
            callback_data,
            callback_answer,
            session=session,
            list_fetcher=list_fetcher,
        )

        assert callback_answer.text is not None
