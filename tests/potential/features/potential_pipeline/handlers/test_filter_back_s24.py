"""S24 §1 — sub-filter back = 1 click to list; no-sub back = fire-and-forget."""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.handlers.filter_menu import (
    handle_pot_filter_back_to_list,
)
from potential.models.enums import (
    CardMode,
    FilterCategory,
    PriorityGroup,
    SubFilterKind,
    TrackStateKind,
)
from potential.models.list_page import CandidateRow, ListPageData
from potential.models.track_state import (
    AnalysisTrackState,
    DifTrackState,
    OtherTrackState,
    PeriodTrackState,
)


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
        track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(),
    )


def _page_data(
    *,
    filter_: FilterCategory | None = None,
    sub_filter: SubFilterKind | None = None,
) -> ListPageData:
    return ListPageData(
        rows=tuple(_row(i) for i in range(1, 4)),
        page=1,
        total_pages=1,
        total=3,
        filter=filter_,
        counts={},
        sub_filter=sub_filter,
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


class TestSubFilterBackOnClick:
    async def test_sub_filter_back_renders_list_not_filter_menu(
        self,
        session: AsyncMock,
        list_fetcher: AsyncMock,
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
        list_fetcher.fetch_page.return_value = _page_data(
            filter_=FilterCategory.TRACK_D,
            sub_filter=SubFilterKind.FLIGHT,
        )

        with patch(
            "potential.features.potential_pipeline.handlers.filter_menu"
            ".fire_and_forget_list_render",
        ) as mock_ff_list:
            await handle_pot_filter_back_to_list(
                _make_callback(),
                session=session,
                list_fetcher=list_fetcher,
            )
            mock_ff_list.assert_called_once()

    async def test_sub_filter_back_does_not_render_filter_menu(
        self,
        session: AsyncMock,
        list_fetcher: AsyncMock,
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
        list_fetcher.fetch_page.return_value = _page_data(
            filter_=FilterCategory.TRACK_D,
        )

        with patch(
            "potential.features.potential_pipeline.handlers.filter_menu"
            ".fire_and_forget_filter_with_list",
        ) as mock_ff_filter:
            await handle_pot_filter_back_to_list(
                _make_callback(),
                session=session,
                list_fetcher=list_fetcher,
            )
            mock_ff_filter.assert_not_called()

    async def test_sub_filter_back_preserves_sub_filter_in_redis(
        self,
        session: AsyncMock,
        list_fetcher: AsyncMock,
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
        list_fetcher.fetch_page.return_value = _page_data(
            filter_=FilterCategory.TRACK_D,
            sub_filter=SubFilterKind.FLIGHT,
        )

        with patch(
            "potential.features.potential_pipeline.handlers.filter_menu"
            ".fire_and_forget_list_render",
        ):
            await handle_pot_filter_back_to_list(
                _make_callback(),
                session=session,
                list_fetcher=list_fetcher,
            )

        session.save_ui_state.assert_not_called()

    async def test_sub_filter_back_fetches_with_sub_filter(
        self,
        session: AsyncMock,
        list_fetcher: AsyncMock,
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
        list_fetcher.fetch_page.return_value = _page_data(
            filter_=FilterCategory.TRACK_D,
            sub_filter=SubFilterKind.FLIGHT,
        )

        with patch(
            "potential.features.potential_pipeline.handlers.filter_menu"
            ".fire_and_forget_list_render",
        ):
            await handle_pot_filter_back_to_list(
                _make_callback(),
                session=session,
                list_fetcher=list_fetcher,
            )

        list_fetcher.fetch_page.assert_called_once()
        call_kwargs = list_fetcher.fetch_page.call_args
        assert call_kwargs.kwargs.get("sub_filter") == SubFilterKind.FLIGHT


class TestNoSubFilterBackFireAndForget:
    async def test_no_sub_back_uses_fire_and_forget(
        self,
        session: AsyncMock,
        list_fetcher: AsyncMock,
    ) -> None:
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
        list_fetcher.fetch_page.return_value = _page_data(
            filter_=FilterCategory.TRACK_D,
        )

        with patch(
            "potential.features.potential_pipeline.handlers.filter_menu"
            ".fire_and_forget_list_render",
        ) as mock_ff_list:
            await handle_pot_filter_back_to_list(
                _make_callback(),
                session=session,
                list_fetcher=list_fetcher,
            )
            mock_ff_list.assert_called_once()
