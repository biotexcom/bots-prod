"""Report .xlsx string templates (docs/system/apps/qa/report.md). All RU/UZ strings
live here (templates.md) — the report service code carries logic only."""

from __future__ import annotations

from apps.potential.services.report.templates.detail import DASH, DetailTemplates
from apps.potential.services.report.templates.headers import HeaderTemplates
from apps.potential.services.report.templates.summary import (
    FLEW_RU,
    FLEW_UZ,
    SummaryTemplates,
)

__all__ = [
    "DASH",
    "FLEW_RU",
    "FLEW_UZ",
    "DetailTemplates",
    "HeaderTemplates",
    "SummaryTemplates",
]
