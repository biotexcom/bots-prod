"""LiveCardByDigits — one LIVE contact that owns a queried phone digit key."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from libs.models.enums import ContactStatus


@dataclass(frozen=True, slots=True)
class LiveCardByDigits:
    """A live card found by a phone's digits, with what the screen must decide on.

    `pseudonym` comes from a LEFT JOIN and is None for an OWNERLESS card — the
    queue's normal state (2850 of 7339 production cards on 2026-07-30). The old
    INNER JOIN made every one of them invisible, which is why the add screen used
    to answer «free» for a number that was already in the base.

    `pipeline_added_at` is what separates a girl who is ACTIVE in the potential
    pipeline from one whose `hot`/`warm` status is only a leftover.
    """

    digits_key: str
    contact_id: int
    status: ContactStatus
    assigned_to: int | None
    pseudonym: str | None
    pipeline_added_at: datetime | None
