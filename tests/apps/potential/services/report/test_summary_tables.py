from __future__ import annotations

from datetime import date

import pytest

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.report import ReportContactRow
from apps.potential.services.report.enums import FailureColumn, FunnelColumn
from apps.potential.services.report.summary_tables import Table, build_summary_tables
from apps.potential.services.report.templates.summary import SummaryTemplates


def test_table_rejects_ragged_row() -> None:
    # The column-count invariant is enforced at construction, not three layers
    # later in the workbook — a mis-sized row would silently mis-align columns.
    Table(headers=["a", "b"], rows=[[1, 2], [3, 4]])  # ok
    with pytest.raises(ValueError, match="expected 2"):
        Table(headers=["a", "b"], rows=[[1, 2], [3]])


def test_funnel_columns_have_one_label_source() -> None:
    # every enum member has a label; emoji-only members are identical RU==UZ
    for fcol in FunnelColumn:
        assert SummaryTemplates.funnel_label(fcol)  # non-empty
    for col in FailureColumn:
        assert SummaryTemplates.failure_label(col)


type _Grouped = dict[str, list[tuple[ReportContactRow, list[CandidateEvent]]]]
_WINDOW = (date(2026, 6, 1), date(2026, 6, 15))


def test_flown_counts_join_without_flight_row(
    folded_join_no_flight: _Grouped,
) -> None:
    # FIX #3: contact_joined_program with no flight_rescheduled still counts in 🛫
    tables = build_summary_tables(
        folded_join_no_flight, window=(date(2026, 6, 1), date(2026, 6, 15))
    )
    funnel = tables.funnel
    flown_col = funnel.headers.index("🛫 улетели")
    total_row = funnel.rows[-1]
    assert total_row[flown_col] == 1


def test_coke_auto_stop_not_counted_as_failure(
    folded_coke_auto_stop: _Grouped,
) -> None:
    tables = build_summary_tables(
        folded_coke_auto_stop, window=(date(2026, 6, 1), date(2026, 6, 15))
    )
    failures = tables.failures
    stopped_col = failures.headers.index("💊 Перестала")
    assert failures.rows[-1][stopped_col] == 0  # auto_trigger stop excluded


def test_distinct_girls_not_event_count(
    folded_double_analyses: _Grouped,
) -> None:
    tables = build_summary_tables(
        folded_double_analyses, window=(date(2026, 6, 1), date(2026, 6, 15))
    )
    funnel = tables.funnel
    an_col = funnel.headers.index("🧪")
    assert funnel.rows[-1][an_col] == 1  # one girl, two analyses → counts once


def test_reassignment_not_counted_as_exit(reassigned_only: _Grouped) -> None:
    # Decision: a reassigned girl is NOT a loss; she appears only in the 🔄 column.
    tables = build_summary_tables(reassigned_only, window=_WINDOW)
    exits = tables.exits
    left_idx = exits.headers.index("Ушло")
    reassign_idx = exits.headers.index("🔄 передано (не потеря)")
    total = exits.rows[-1]
    assert total[left_idx] == 0
    assert total[reassign_idx] == 1


def test_doctor1_reject_counts_as_failure(doctor1_rejected: _Grouped) -> None:
    # 🥼 Не подходит = a Doctor-1 reject verdict in the window.
    tables = build_summary_tables(doctor1_rejected, window=_WINDOW)
    failures = tables.failures
    idx = failures.headers.index("🥼 Не подходит")
    assert failures.rows[-1][idx] == 1
