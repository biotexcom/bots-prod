"""S59 Bugfix 5: sub_filter color preserved on filter re-entry."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from apps.potential.features.potential_pipeline.handlers.filter_menu import (
    handle_pot_filter_pick,
)
from apps.potential.models.enums import FilterCategory, SubFilterKind


async def test_reentry_passes_sub_filter_to_render() -> None:
    """Re-entering the same category must pass current_sub to the render call."""
    callback = MagicMock()
    callback.from_user.id = 123
    callback.bot = MagicMock()

    callback_data = MagicMock()
    callback_data.category = FilterCategory.TRACK_A

    callback_answer = MagicMock()

    session = AsyncMock()
    session.get_handler_state.return_value = (
        999,
        {
            "filter": "track_a",
            "sub_filter": "coke",
            "page": 1,
            "opened_contact_id": None,
            "search_query": None,
        },
    )

    counts_reader = AsyncMock()
    counts_reader.compute_counts.return_value = {FilterCategory.TRACK_A: 5}

    page_data = MagicMock()
    page_data.rows = [MagicMock()]
    page_data.sub_counts = {SubFilterKind.COKE: 3}

    list_fetcher = AsyncMock()
    list_fetcher.fetch_page.return_value = page_data

    with (
        patch(
            "apps.potential.features.potential_pipeline.handlers.filter_menu.fire_and_forget_filter_with_list"
        ) as mock_render,
        patch(
            "apps.potential.features.potential_pipeline.handlers.filter_menu.build_list_text",
            return_value="list text",
        ),
    ):
        await handle_pot_filter_pick(
            callback=callback,
            callback_data=callback_data,
            callback_answer=callback_answer,
            session=session,
            counts_reader=counts_reader,
            list_fetcher=list_fetcher,
        )
        mock_render.assert_called_once()
        assert mock_render.call_args.kwargs.get("sub_filter") == SubFilterKind.COKE
