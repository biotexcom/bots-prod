"""The `doctor_cases` row as a frozen domain model."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class DoctorCase:
    """A `doctor_cases` row: one girl's case with one doctor."""

    id: int
    contact_id: int
    doctor_id: int
    topic_thread_id: int | None
    pending_question: bool
    last_activity_at: datetime
    # ф5а §4.9 (D4): the group this case was ROUTED under — the routing truth
    # for a doctor holding duties in TWO groups. NULL for legacy rows (readers
    # fall back to the doctor's first-duty methods; backwards-read, database.md §19).
    group_db_id: int | None = None
