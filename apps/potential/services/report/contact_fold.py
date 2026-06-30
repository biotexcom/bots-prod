"""Single source for folding a report contact into a `CandidateRow`. Shared by
the detailed-row, summary-table, and compact-data builders so the `ContactRow`
wrapper (and its one `type: ignore`) lives in exactly one place (DRY)."""

from __future__ import annotations

from datetime import date

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.list_page import CandidateRow, ContactRow
from apps.potential.models.report import ReportContactRow
from apps.potential.services.track_state.fold import build_candidate_row


def fold_report_contact(
    contact: ReportContactRow, events: list[CandidateEvent], now: date
) -> CandidateRow:
    return build_candidate_row(
        ContactRow(
            id=contact.id,
            name=contact.name,
            pipeline_added_at=contact.pipeline_added_at,  # type: ignore[arg-type]
            program_type=contact.program_type,
        ),
        events,
        now=now,
    )
