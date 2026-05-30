"""ArchiveHistory — latest archive reason + total count for a phone (AD3)."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class ArchiveHistory:
    """Newest archive record matching a contact's phone(s), plus total count.

    reason is the RAW stored trash_reason (disposition value or 'dead_number');
    it is mapped to a short bilingual label at render time, NOT here.
    """

    reason: str
    archived_at: datetime
    count: int
