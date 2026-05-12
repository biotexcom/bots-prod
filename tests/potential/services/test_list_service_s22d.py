"""S22d — ListPageService sub_filter + sub_counts."""

from __future__ import annotations

from datetime import datetime

from potential.models.enums import (
    FilterCategory,
    SubFilterKind,
)
from potential.models.list_page import ContactRow
from potential.services.list_service import ListPageService


class FakeReader:
    def __init__(self, rows: list[ContactRow]) -> None:
        self._rows = rows

    async def get_page(
        self, tid: int, *, filter_: FilterCategory | None,
        offset: int, limit: int,
    ) -> list[ContactRow]:
        return self._rows

    async def count_active(self, tid: int) -> int:
        return len(self._rows)


class FakeEvents:
    async def get_batch_for_contacts(
        self, contact_ids: list[int],
    ) -> dict[int, list[object]]:
        return {}


class FakeCounts:
    async def compute_counts(self, tid: int) -> dict[FilterCategory, int]:
        return dict.fromkeys(FilterCategory, 0)


def _make_service(n: int = 5) -> ListPageService:
    rows = [
        ContactRow(id=i, name=f"name-{i}", pipeline_added_at=datetime(2026, 4, 1))
        for i in range(1, n + 1)
    ]
    return ListPageService(
        reader=FakeReader(rows),  # type: ignore[arg-type]
        events=FakeEvents(),  # type: ignore[arg-type]
        counts_reader=FakeCounts(),
    )


class TestSubCounts:
    async def test_multi_icon_filter_returns_sub_counts(self) -> None:
        svc = _make_service(5)
        result = await svc.fetch_page(
            1, filter_=FilterCategory.TRACK_A, page=1,
        )
        assert result.sub_counts is not None
        assert SubFilterKind.COKE in result.sub_counts
        assert SubFilterKind.PERIOD in result.sub_counts

    async def test_single_icon_filter_no_sub_counts(self) -> None:
        svc = _make_service(5)
        result = await svc.fetch_page(
            1, filter_=FilterCategory.NEW, page=1,
        )
        assert result.sub_counts is None

    async def test_no_filter_no_sub_counts(self) -> None:
        svc = _make_service(5)
        result = await svc.fetch_page(1, filter_=None, page=1)
        assert result.sub_counts is None


class TestSubFilterNarrowing:
    async def test_sub_filter_passed_through_to_result(self) -> None:
        svc = _make_service(5)
        result = await svc.fetch_page(
            1, filter_=FilterCategory.TRACK_A, page=1,
            sub_filter=SubFilterKind.COKE,
        )
        assert result.sub_filter == SubFilterKind.COKE

    async def test_sub_filter_none_by_default(self) -> None:
        svc = _make_service(5)
        result = await svc.fetch_page(
            1, filter_=FilterCategory.TRACK_A, page=1,
        )
        assert result.sub_filter is None
