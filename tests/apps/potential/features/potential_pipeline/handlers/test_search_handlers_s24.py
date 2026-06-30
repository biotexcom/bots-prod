"""S24 §3 — search handlers use fire-and-forget renders."""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from structlog.testing import capture_logs

from apps.potential.features.potential_pipeline.handlers.search import (
    handle_pot_search_page,
    handle_search_back,
    handle_search_reset,
    handle_search_text_input,
)
from apps.potential.models.enums import (
    CardMode,
    PriorityGroup,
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
        filter=None,
        counts={},
    )


def _make_callback(tid: int = 111) -> MagicMock:
    cb = MagicMock()
    cb.from_user = MagicMock(id=tid)
    cb.bot = AsyncMock()
    return cb


def _make_message(tid: int = 111, text: str = "test") -> MagicMock:
    msg = MagicMock()
    msg.from_user = MagicMock(id=tid)
    msg.bot = AsyncMock()
    msg.text = text
    msg.delete = AsyncMock()
    msg.answer = AsyncMock()
    return msg


@pytest.fixture()
def session() -> AsyncMock:
    s = AsyncMock()
    s.get_ui_state.return_value = {
        "page": 1,
        "filter": None,
        "opened_contact_id": None,
        "search_query": None,
        "sub_filter": None,
    }
    return s


@pytest.fixture()
def trainee_session() -> AsyncMock:
    ts = AsyncMock()
    ts.get_main_msg_id.return_value = 999
    return ts


@pytest.fixture()
def list_fetcher() -> AsyncMock:
    lf = AsyncMock()
    lf.fetch_page.return_value = _page_data()
    return lf


@pytest.fixture()
def state() -> AsyncMock:
    return AsyncMock()


@pytest.fixture()
def callback_answer() -> MagicMock:
    return MagicMock()


class TestSearchTextInputFireAndForget:
    async def test_uses_fire_and_forget(
        self,
        session: AsyncMock,
        trainee_session: AsyncMock,
        list_fetcher: AsyncMock,
        state: AsyncMock,
    ) -> None:
        with patch(
            "apps.potential.features.potential_pipeline.handlers.search"
            ".fire_and_forget_search_with_list",
        ) as mock_ff:
            await handle_search_text_input(
                _make_message(),
                state,
                session=session,
                trainee_session=trainee_session,
                list_fetcher=list_fetcher,
            )
            mock_ff.assert_called_once()


class TestSearchResetFireAndForget:
    async def test_reset_exits_overlay_to_plain_list(
        self,
        session: AsyncMock,
        trainee_session: AsyncMock,
        list_fetcher: AsyncMock,
        state: AsyncMock,
        callback_answer: MagicMock,
    ) -> None:
        # B9: reset clears the query AND leaves the overlay → a PLAIN list
        # render (filter None, page 1), not a search-shaped re-render.
        session.get_ui_state.return_value["search_query"] = "old"
        with (
            patch(
                "apps.potential.features.potential_pipeline.handlers.search"
                ".fire_and_forget_list_render",
            ) as mock_plain,
            patch(
                "apps.potential.features.potential_pipeline.handlers.search"
                ".fire_and_forget_search_with_list",
            ) as mock_search,
        ):
            await handle_search_reset(
                _make_callback(),
                callback_answer,
                state,
                session=session,
                trainee_session=trainee_session,
                list_fetcher=list_fetcher,
            )
        mock_plain.assert_called_once()
        mock_search.assert_not_called()
        state.set_state.assert_awaited_once_with(None)
        list_fetcher.fetch_page.assert_awaited_once_with(111, filter_=None, page=1)

    async def test_reset_no_query_no_render_no_state_change(
        self,
        session: AsyncMock,
        trainee_session: AsyncMock,
        list_fetcher: AsyncMock,
        state: AsyncMock,
        callback_answer: MagicMock,
    ) -> None:
        # No query entered → "nothing to reset" popup, no render, no state change.
        session.get_ui_state.return_value["search_query"] = None
        with (
            patch(
                "apps.potential.features.potential_pipeline.handlers.search"
                ".fire_and_forget_list_render",
            ) as mock_plain,
            patch(
                "apps.potential.features.potential_pipeline.handlers.search"
                ".fire_and_forget_search_with_list",
            ) as mock_search,
        ):
            await handle_search_reset(
                _make_callback(),
                callback_answer,
                state,
                session=session,
                trainee_session=trainee_session,
                list_fetcher=list_fetcher,
            )
        mock_plain.assert_not_called()
        mock_search.assert_not_called()
        state.set_state.assert_not_awaited()

    async def test_reset_no_msg_id_still_exits_overlay(
        self,
        session: AsyncMock,
        trainee_session: AsyncMock,
        list_fetcher: AsyncMock,
        state: AsyncMock,
        callback_answer: MagicMock,
    ) -> None:
        # Lost main-message id: the overlay exit (set_state BEFORE the msg_id
        # guard) must still happen, no render is fired, and the branch leaves
        # a warning log trail.
        session.get_ui_state.return_value["search_query"] = "old"
        trainee_session.get_main_msg_id.return_value = None
        with (
            patch(
                "apps.potential.features.potential_pipeline.handlers.search"
                ".fire_and_forget_list_render",
            ) as mock_plain,
            capture_logs() as cap,
        ):
            await handle_search_reset(
                _make_callback(),
                callback_answer,
                state,
                session=session,
                trainee_session=trainee_session,
                list_fetcher=list_fetcher,
            )
        state.set_state.assert_awaited_once_with(None)
        mock_plain.assert_not_called()
        list_fetcher.fetch_page.assert_not_awaited()
        assert [e for e in cap if e["event"] == "pot_search_reset_no_msg_id"]


class TestSearchBackFireAndForget:
    async def test_uses_fire_and_forget(
        self,
        session: AsyncMock,
        trainee_session: AsyncMock,
        list_fetcher: AsyncMock,
        state: AsyncMock,
    ) -> None:
        with patch(
            "apps.potential.features.potential_pipeline.handlers.search"
            ".fire_and_forget_list_render",
        ) as mock_ff:
            await handle_search_back(
                _make_callback(),
                state,
                session=session,
                trainee_session=trainee_session,
                list_fetcher=list_fetcher,
            )
            mock_ff.assert_called_once()


class TestSearchPageFireAndForget:
    async def test_uses_fire_and_forget(
        self,
        session: AsyncMock,
        trainee_session: AsyncMock,
        list_fetcher: AsyncMock,
        callback_answer: MagicMock,
    ) -> None:
        from apps.potential.features.potential_pipeline.callbacks import PotSearchPage

        cb_data = PotSearchPage(page=2)
        with patch(
            "apps.potential.features.potential_pipeline.handlers.search"
            ".fire_and_forget_search_with_list",
        ) as mock_ff:
            await handle_pot_search_page(
                _make_callback(),
                cb_data,
                callback_answer,
                session=session,
                trainee_session=trainee_session,
                list_fetcher=list_fetcher,
            )
            mock_ff.assert_called_once()
