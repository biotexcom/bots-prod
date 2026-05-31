"""ArchiveHistory — latest archive reason + total count for a phone (AD3)."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class ArchiveHistory:
    """Newest archive record matching a contact's phone(s), plus total count.

    `reason` is the RAW stored trash_reason (disposition value or 'dead_number');
    it is the обзвон fallback, mapped to a label at render time.

    `reason_code` / `full_ru` / `full_uz` come from the latest `contact_archived`
    event in `candidate_events` for the matched (newest) trash row. `reason_code`
    is None when that row has NO event (i.e. it was archived from обзвон, not from
    the Потенциальные pipeline). The free-text fields default to "".
    """

    reason: str
    archived_at: datetime
    count: int
    reason_code: str | None = None
    full_ru: str = ""
    full_uz: str = ""
