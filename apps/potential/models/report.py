"""Models for the Потенциальные analytics report (MCP1)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from apps.potential.models.enums import ProgramType

# ReportFile lives in libs/ (generic across report tools — see MCP2) and is
# re-exported here so existing `potential` imports keep their path.
from libs.models.report_file import ReportFile

__all__ = ["ReportContactRow", "ReportFile"]


class ReportContactRow(BaseModel):
    """One pipeline girl as pulled for the report (contact fields only; her
    events are fetched separately and folded)."""

    model_config = ConfigDict(frozen=True)

    id: int
    name: str | None
    source: str | None
    # The DB column carries a CHECK constraint to exactly these values (or NULL),
    # so the precise enum is safe here — Pydantic coerces the stored string.
    program_type: ProgramType | None
    pipeline_added_at: datetime | None
    assigned_to: int
    status: str
    manager_name: str  # pseudonym; "—" if the manager row is missing
