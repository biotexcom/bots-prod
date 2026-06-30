"""ListPageService contract tests -- single-flow fetch_page (Phase S63).

Post-S63 contract: the service takes only `reader` + `events`. It runs
`get_page` once (total = len(rows)), bulk-fetches + folds events once, and
computes per-category counts inline unless the caller preloads them. It never
calls `count_active` or any `FilterCountsReader`.
"""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import CardMode, EventType, FilterCategory
from apps.potential.models.list_page import ContactRow
from apps.potential.models.period_enums import PeriodKind
from apps.potential.services.filter_counts_service import FilterCountsService
from apps.potential.services.list_service import ListPageService


def _contact_row(i: int) -> ContactRow:
    return ContactRow(id=i, name=f"C{i}", pipeline_added_at=datetime(2026, 4, 1))


def _pipeline_event(contact_id: int) -> CandidateEvent:
    return CandidateEvent(
        id=contact_id * 1000,
        contact_id=contact_id,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={"disposition": "wants_program"},
        created_at=datetime(2026, 4, 1, tzinfo=UTC),
        created_by=8600100901,
    )


def _analysis_event(contact_id: int) -> CandidateEvent:
    """A scheduled analysis — lands the contact on a non-NEW track."""
    return CandidateEvent(
        id=contact_id * 1000 + 1,
        contact_id=contact_id,
        event_type=EventType.ACTION_SCHEDULED,
        payload={
            "kind": "analysis",
            "appointment_date": "2026-04-25",
            "is_retake": False,
        },
        created_at=datetime(2026, 4, 20, tzinfo=UTC),
        created_by=8600100901,
    )


@pytest.fixture
def fake_reader() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def fake_events() -> AsyncMock:
    return AsyncMock()


async def test_empty_list_returns_empty_page(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = []
    fake_events.get_batch_for_contacts.return_value = {}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page = await svc.fetch_page(telegram_id=1, filter_=None, page=1)

    assert page.rows == ()
    assert page.page == 1
    assert page.total_pages == 0
    assert page.total == 0
    assert page.total_unfiltered is None


async def test_rows_fully_populated(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = [
        ContactRow(id=42, name="Маша", pipeline_added_at=datetime(2026, 4, 21)),
    ]
    fake_events.get_batch_for_contacts.return_value = {42: []}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page = await svc.fetch_page(telegram_id=1, filter_=None, page=1)

    assert len(page.rows) == 1
    row = page.rows[0]
    assert row.id == 42
    assert row.name == "Маша"
    assert row.period.kind == PeriodKind.EMPTY
    assert row.card_mode == CardMode.NORMAL


async def test_fetch_page_no_counts_does_not_call_counts_reader_or_count_active(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = []
    fake_events.get_batch_for_contacts.return_value = {}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    await svc.fetch_page(1, filter_=None, page=1)

    fake_reader.get_page.assert_awaited_once()
    fake_reader.count_active.assert_not_awaited()
    fake_events.get_batch_for_contacts.assert_not_awaited()  # no rows → skip batch


async def test_events_batch_fetched_when_rows_present(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = [
        ContactRow(id=1, name="A", pipeline_added_at=datetime(2026, 4, 1)),
        ContactRow(id=2, name="B", pipeline_added_at=datetime(2026, 4, 2)),
    ]
    fake_events.get_batch_for_contacts.return_value = {1: [], 2: []}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    await svc.fetch_page(1, filter_=None, page=1)

    fake_events.get_batch_for_contacts.assert_awaited_once_with([1, 2])


async def test_total_unfiltered_equals_row_count_when_filter_active(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    """S63: total_unfiltered = len(all active rows), not a separate COUNT(*)."""
    rows = [_contact_row(i) for i in range(1, 48)]  # 47 active rows
    fake_reader.get_page.return_value = rows
    fake_events.get_batch_for_contacts.return_value = {r.id: [] for r in rows}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page_data = await svc.fetch_page(
        1,
        filter_=FilterCategory.NEW,
        page=1,
    )

    assert page_data.total_unfiltered == 47
    fake_reader.count_active.assert_not_awaited()


async def test_counts_computed_inline_from_rows_when_not_preloaded(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    rows = [_contact_row(1)]
    fake_reader.get_page.return_value = rows
    fake_events.get_batch_for_contacts.return_value = {1: [_pipeline_event(1)]}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page_data = await svc.fetch_page(1, filter_=None, page=1)

    assert set(page_data.counts) == set(FilterCategory)  # every category keyed
    assert all(isinstance(v, int) for v in page_data.counts.values())
    # Concrete values lock the loop body (matches_filter + increment): a
    # freshly-added pipeline row is NEW only, not on any track. Without this
    # `+=1`→`+=2`, predicate inversion, or a dropped increment would survive.
    assert page_data.counts[FilterCategory.NEW] == 1
    assert page_data.counts[FilterCategory.TRACK_A] == 0
    # Total across categories is exactly 1 — catches a predicate that wrongly
    # matched the row into a second category.
    assert sum(page_data.counts.values()) == 1


async def test_inline_counts_match_filter_counts_service(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    """S63 drift-lock: ListPageService._compute_counts MUST produce the same
    per-category dict as FilterCountsService.compute_counts for identical
    events. The two fold rows differently (real vs dummy name/sort_key) yet
    must agree because matches_filter reads only track-state fields. If one
    fold path drifts, list badges and the filter menu silently diverge.
    """
    rows = [_contact_row(1), _contact_row(2), _contact_row(3)]
    events = {
        1: [_pipeline_event(1)],  # NEW
        2: [_analysis_event(2)],  # on a track
        3: [],  # empty
    }

    fake_reader.get_page.return_value = rows
    fake_events.get_batch_for_contacts.return_value = events
    list_page = await ListPageService(
        reader=fake_reader, events=fake_events
    ).fetch_page(1, filter_=None, page=1)

    fc_reader = AsyncMock()
    fc_reader.get_active_ids.return_value = {r.id: None for r in rows}
    fc_events = AsyncMock()
    fc_events.get_batch_for_contacts.return_value = events
    fc_counts = await FilterCountsService(
        reader=fc_reader, events=fc_events
    ).compute_counts(1)

    assert list_page.counts == fc_counts
    # Guard the lock is meaningful: the fixture must populate >1 category.
    assert sum(1 for v in list_page.counts.values() if v) >= 2


async def test_preloaded_counts_passed_through(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = []
    fake_events.get_batch_for_contacts.return_value = {}
    preloaded = dict.fromkeys(FilterCategory, 0)
    preloaded[FilterCategory.NEW] = 5

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page_data = await svc.fetch_page(1, filter_=None, page=1, counts=preloaded)

    assert page_data.counts is preloaded


async def test_filter_excludes_non_matching_rows(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    """PERIOD filter: a NEW row (all-empty tracks) must NOT match."""
    fake_reader.get_page.return_value = [
        ContactRow(id=1, name="A", pipeline_added_at=datetime(2026, 4, 1)),
    ]
    fake_events.get_batch_for_contacts.return_value = {1: []}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page = await svc.fetch_page(
        1,
        filter_=FilterCategory.TRACK_A,
        page=1,
    )

    assert page.rows == ()
    assert page.total == 0
    assert page.total_unfiltered == 1


async def test_page_clamped_when_filter_shrinks_set(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    """PM-S7-3: page=99 with 1 matching row -> clamped to page=1."""
    fake_reader.get_page.return_value = [
        ContactRow(id=1, name="A", pipeline_added_at=datetime(2026, 4, 1)),
    ]
    fake_events.get_batch_for_contacts.return_value = {1: [_pipeline_event(1)]}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page = await svc.fetch_page(
        1,
        filter_=FilterCategory.NEW,
        page=99,
    )

    assert page.page == 1  # clamped
    assert len(page.rows) == 1


def test_candidate_row_carries_per_stage_doctor_2nd() -> None:
    """List rows expose the SAME per-stage track-B boxes the card does."""
    from datetime import date

    from apps.potential.models.enums import TrackBStageKind

    cr = ContactRow(
        id=55,
        name="Камola",
        pipeline_added_at=datetime(2026, 5, 1, tzinfo=UTC),
        program_type="surrogate_donor",
    )
    events = [
        CandidateEvent(
            id=669,
            contact_id=55,
            event_type=EventType.ACTION_SCHEDULED,
            payload={"kind": "doctor_2nd", "scheduled_date": "2026-05-18"},
            created_at=datetime(2026, 5, 18, tzinfo=UTC),
            created_by=1,
        ),
    ]
    row = ListPageService._build_candidate_row(cr, events, now=date(2026, 6, 5))
    assert row.doctor_2nd.kind == TrackBStageKind.ACTIVE
    assert row.doctor_2nd.scheduled_date == date(2026, 5, 18)


def test_candidate_row_carries_effective_program() -> None:
    """B8: the list row's effective_program matches compute_effective_program
    (a rejected surrogate_donor downgrades to surrogate)."""
    from datetime import date

    cr = ContactRow(
        id=56,
        name="Dilnoza",
        pipeline_added_at=datetime(2026, 5, 1, tzinfo=UTC),
        program_type="surrogate_donor",
    )
    events = [
        CandidateEvent(
            id=700,
            contact_id=56,
            event_type=EventType.ANALYSIS_DONOR_RESULT,
            payload={"verdict": "rejected"},
            created_at=datetime(2026, 5, 20, tzinfo=UTC),
            created_by=1,
        ),
    ]
    row = ListPageService._build_candidate_row(cr, events, now=date(2026, 6, 5))
    assert row.effective_program == "surrogate"


def test_candidate_row_donor_program_icon_source() -> None:
    from datetime import date

    cr = ContactRow(
        id=57,
        name="Aziza",
        pipeline_added_at=datetime(2026, 5, 1, tzinfo=UTC),
        program_type="donor",
    )
    row = ListPageService._build_candidate_row(cr, [], now=date(2026, 6, 5))
    assert row.effective_program == "donor"
