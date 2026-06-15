from __future__ import annotations

from datetime import date

from potential.services.report.summary_tables import build_summary_tables


def test_flown_counts_join_without_flight_row(folded_join_no_flight):
    # FIX #3: contact_joined_program with no flight_rescheduled still counts in 🛫
    tables = build_summary_tables(folded_join_no_flight,
                                  window=(date(2026, 6, 1), date(2026, 6, 15)))
    funnel = tables.funnel
    flown_col = funnel.headers.index("🛫 улетели")
    total_row = funnel.rows[-1]
    assert total_row[flown_col] == 1


def test_coke_auto_stop_not_counted_as_failure(folded_coke_auto_stop):
    tables = build_summary_tables(folded_coke_auto_stop,
                                  window=(date(2026, 6, 1), date(2026, 6, 15)))
    failures = tables.failures
    stopped_col = failures.headers.index("💊 Перестала")
    assert failures.rows[-1][stopped_col] == 0  # auto_trigger stop excluded


def test_distinct_girls_not_event_count(folded_double_analyses):
    tables = build_summary_tables(folded_double_analyses,
                                  window=(date(2026, 6, 1), date(2026, 6, 15)))
    funnel = tables.funnel
    an_col = funnel.headers.index("🧪")
    assert funnel.rows[-1][an_col] == 1  # one girl, two analyses → counts once
