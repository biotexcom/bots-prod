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
