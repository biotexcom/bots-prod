"""S57 Bugfix 3: ◀ Назад from Level 2 preserves sub_filter."""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from apps.potential.features.potential_pipeline.handlers.filter_menu import (
    handle_pot_filter_back_from_sub,
)
from apps.potential.models.enums import (
    CardMode,
    FilterCategory,
    PriorityGroup,
    SubFilterKind,
    TrackStateKind,
)
from apps.potential.models.list_page import CandidateRow, ListPageData
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from libs.core.i18n import _lang_var


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _row(i: int) -> CandidateRow:
    return CandidateRow(
        id=i,
        name=f"n{i}",
        pipeline_added_at=datetime(2026, 4, 1),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, -i),
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(),
    )


def _page_data() -> ListPageData:
    return ListPageData(
        rows=tuple(_row(i) for i in range(1, 4)),
        page=1,
        total_pages=1,
        total=3,
        filter=FilterCategory.TRACK_D,
        counts={},
        sub_filter=SubFilterKind.FLIGHT,
    )


def _make_callback(tid: int = 111) -> MagicMock:
    cb = MagicMock()
    cb.from_user = MagicMock(id=tid)
    cb.bot = AsyncMock()
    return cb


@pytest.fixture()
def session() -> AsyncMock:
    return AsyncMock()


@pytest.fixture()
def list_fetcher() -> AsyncMock:
    return AsyncMock()


@pytest.fixture()
def counts_reader() -> AsyncMock:
    m = AsyncMock()
    m.compute_counts.return_value = {}
    return m


class TestSubFilterPreservedOnBack:
    """S57: ◀ Назад from level 2 → level 1 preserves sub_filter in Redis and fetch."""

    async def test_saves_sub_filter_to_redis(
        self,
        session: AsyncMock,
        list_fetcher: AsyncMock,
        counts_reader: AsyncMock,
    ) -> None:
        session.get_handler_state.return_value = (
            999,
            {
                "page": 1,
                "filter": "track_d",
                "opened_contact_id": None,
                "search_query": None,
                "sub_filter": "flight",
            },
        )
        list_fetcher.fetch_page.return_value = _page_data()

        with patch(
            "apps.potential.features.potential_pipeline.handlers.filter_menu"
            ".fire_and_forget_filter_with_list",
        ):
            await handle_pot_filter_back_from_sub(
                _make_callback(),
                session=session,
                list_fetcher=list_fetcher,
                counts_reader=counts_reader,
            )
            save_call = session.save_ui_state.call_args
            assert save_call.kwargs["sub_filter"] == "flight"

    async def test_passes_sub_filter_to_fetch_page(
        self,
        session: AsyncMock,
        list_fetcher: AsyncMock,
        counts_reader: AsyncMock,
    ) -> None:
        session.get_handler_state.return_value = (
            999,
            {
                "page": 1,
                "filter": "track_d",
                "opened_contact_id": None,
                "search_query": None,
                "sub_filter": "flight",
            },
        )
        list_fetcher.fetch_page.return_value = _page_data()

        with patch(
            "apps.potential.features.potential_pipeline.handlers.filter_menu"
            ".fire_and_forget_filter_with_list",
        ):
            await handle_pot_filter_back_from_sub(
                _make_callback(),
                session=session,
                list_fetcher=list_fetcher,
                counts_reader=counts_reader,
            )
            fetch_call = list_fetcher.fetch_page.call_args
            assert fetch_call.kwargs.get("sub_filter") == SubFilterKind.FLIGHT

    async def test_logs_sub_filter(
        self,
        session: AsyncMock,
        list_fetcher: AsyncMock,
        counts_reader: AsyncMock,
    ) -> None:
        session.get_handler_state.return_value = (
            999,
            {
                "page": 1,
                "filter": "track_d",
                "opened_contact_id": None,
                "search_query": None,
                "sub_filter": "flight",
            },
        )
        list_fetcher.fetch_page.return_value = _page_data()

        with (
            patch(
                "apps.potential.features.potential_pipeline.handlers.filter_menu"
                ".fire_and_forget_filter_with_list",
            ),
            patch(
                "apps.potential.features.potential_pipeline.handlers.filter_menu.logger",
            ) as mock_logger,
        ):
            await handle_pot_filter_back_from_sub(
                _make_callback(),
                session=session,
                list_fetcher=list_fetcher,
                counts_reader=counts_reader,
            )
            mock_logger.info.assert_called_once()
            log_kwargs = mock_logger.info.call_args.kwargs
            assert log_kwargs.get("sub_filter") == "flight"

    async def test_null_sub_filter_stays_null(
        self,
        session: AsyncMock,
        list_fetcher: AsyncMock,
        counts_reader: AsyncMock,
    ) -> None:
        """No sub-filter selected → stays None through back navigation."""
        session.get_handler_state.return_value = (
            999,
            {
                "page": 1,
                "filter": "track_d",
                "opened_contact_id": None,
                "search_query": None,
                "sub_filter": None,
            },
        )
        list_fetcher.fetch_page.return_value = _page_data()

        with patch(
            "apps.potential.features.potential_pipeline.handlers.filter_menu"
            ".fire_and_forget_filter_with_list",
        ):
            await handle_pot_filter_back_from_sub(
                _make_callback(),
                session=session,
                list_fetcher=list_fetcher,
                counts_reader=counts_reader,
            )
            save_call = session.save_ui_state.call_args
            assert save_call.kwargs["sub_filter"] is None
