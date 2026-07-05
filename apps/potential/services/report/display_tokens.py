"""Backwards-compatible token accessors for the .xlsx. ALL RU/UZ strings now
live in `apps.potential.services.report.templates`; this module carries NO `_t(...)`
— it only re-exports the template methods under their historical names so the
existing import paths (`detailed_rows`, `pipeline_report_service`) stay stable."""

from __future__ import annotations

from apps.potential.services.report.templates.detail import DASH, DetailTemplates
from apps.potential.services.report.templates.headers import HeaderTemplates
from apps.potential.services.report.templates.summary import (
    FLEW_RU,
    FLEW_UZ,
    SummaryTemplates,
)

__all__ = [
    "COLUMN_COUNT",
    "DASH",
    "FLEW_RU",
    "FLEW_UZ",
    "action_label",
    "column_headers",
    "conv_col",
    "entered_col",
    "entry_token",
    "exit_archive",
    "exit_reassigned",
    "exit_to_calling",
    "exits_sheet_title",
    "failures_sheet_title",
    "flew_col",
    "left_col",
    "manager_col",
    "program_token",
    "programs_sheet_title",
    "reentry_tag",
    "source_col",
    "source_token",
    "sources_sheet_title",
    "subrow_came",
    "subrow_extension",
    "subrow_lab_message",
    "subrow_reschedule",
    "summary_sheet_title",
    "total_row",
]

# Detail-sheet headers.
column_headers = HeaderTemplates.column_headers
COLUMN_COUNT: int = HeaderTemplates.COLUMN_COUNT

# Detail-row tokens.
program_token = DetailTemplates.program_token
source_token = DetailTemplates.source_token
entry_token = DetailTemplates.entry_token
reentry_tag = DetailTemplates.reentry_tag
action_label = DetailTemplates.action_label
subrow_reschedule = DetailTemplates.subrow_reschedule
subrow_extension = DetailTemplates.subrow_extension
subrow_came = DetailTemplates.subrow_came
subrow_lab_message = DetailTemplates.subrow_lab_message
exit_archive = DetailTemplates.exit_archive
exit_to_calling = DetailTemplates.exit_to_calling
exit_reassigned = DetailTemplates.exit_reassigned

# Summary-sheet titles + column labels.
summary_sheet_title = SummaryTemplates.summary_sheet_title
failures_sheet_title = SummaryTemplates.failures_sheet_title
exits_sheet_title = SummaryTemplates.exits_sheet_title
sources_sheet_title = SummaryTemplates.sources_sheet_title
programs_sheet_title = SummaryTemplates.programs_sheet_title
manager_col = SummaryTemplates.manager_col
entered_col = SummaryTemplates.entered_col
left_col = SummaryTemplates.left_col
conv_col = SummaryTemplates.conv_col
total_row = SummaryTemplates.total_row
flew_col = SummaryTemplates.flew_col
source_col = SummaryTemplates.source_col
