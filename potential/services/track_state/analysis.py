"""Shared Track B helpers: tolerant ISO-date parser + schedule-chain bookkeeping.

`parse_iso_date` and `EventChain` are imported by the per-stage folds
(`compute_analyses` / `compute_doctor_1st` / `compute_doctor_2nd` /
`compute_treatment`). The former monolithic Track B fold was removed once the
list and the card both read the four per-stage states (design §4, Level 1).
"""

from __future__ import annotations

from datetime import date


class EventChain:
    """previous_event_id bookkeeping for one ACTION_SCHEDULED chain.

    Seeded with the schedule event id; every accepted ACTION_EXTENDED joins
    the set, so a closing event may reference ANY id in the chain — e.g. a
    verdict flow that stashed the original schedule id before a concurrent
    reschedule. Third copy of this logic (analyses + both doctor folds) —
    extracted per the rule of three.
    """

    __slots__ = ("_ids",)

    def __init__(self) -> None:
        self._ids: set[int] = set()

    def start(self, event_id: int) -> None:
        self._ids = {event_id}

    def extend(self, event_id: int) -> None:
        self._ids.add(event_id)

    def accepts(self, previous_event_id: object) -> bool:
        return previous_event_id in self._ids

    def reset(self) -> None:
        self._ids = set()


def parse_iso_date(raw: str) -> date:
    """Tolerant parser for payload date strings.

    Accepts both pure-date ISO ('2026-04-02') and full-datetime ISO
    ('2026-04-02T00:00:00') because an earlier analyses_picker handler stored the
    calendar's `datetime` return as `.isoformat()` without coercing to date.
    Raises `ValueError` on a non-ISO string; callers fold per-contact and the
    list/counts services catch `(ValueError, KeyError)` at the contact boundary
    (Bug 4) so one damaged payload can't blank the whole page. Both prod and dev
    are currently clean (0 malformed / 0 missing-key date payloads, verified
    2026-06-05) — this is a defensive guard, not an active repair.
    """
    return date.fromisoformat(raw.split("T", 1)[0])
