"""S22c §15 — ListPageService sets total_unfiltered for search queries."""

from __future__ import annotations

from datetime import datetime

from potential.models.enums import FilterCategory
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


def _make_service(n: int = 10) -> ListPageService:
    rows = [
        ContactRow(id=i, name=f"name-{i}", pipeline_added_at=datetime(2026, 4, 1))
        for i in range(1, n + 1)
    ]
    return ListPageService(
        reader=FakeReader(rows),  # type: ignore[arg-type]
        events=FakeEvents(),  # type: ignore[arg-type]
        counts_reader=FakeCounts(),
    )


class TestTotalUnfilteredForSearch:
    async def test_search_sets_total_unfiltered(self) -> None:
        svc = _make_service(10)
        result = await svc.fetch_page(1, filter_=None, page=1, search_query="name-1")
        assert result.total_unfiltered is not None
        assert result.total_unfiltered == 10

    async def test_no_filter_no_search_total_unfiltered_is_none(self) -> None:
        svc = _make_service(10)
        result = await svc.fetch_page(1, filter_=None, page=1)
        assert result.total_unfiltered is None

    async def test_filter_sets_total_unfiltered(self) -> None:
        svc = _make_service(10)
        result = await svc.fetch_page(1, filter_=FilterCategory.NEW, page=1)
        assert result.total_unfiltered is not None
