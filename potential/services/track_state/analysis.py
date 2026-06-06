"""Shared Track B helper: tolerant ISO-date parser.

`parse_iso_date` is imported by the four per-stage folds
(`compute_analyses` / `compute_doctor_1st` / `compute_doctor_2nd` /
`compute_treatment`). The former monolithic Track B fold was removed once the
list and the card both read the four per-stage states (design §4, Level 1).
"""

from __future__ import annotations

from datetime import date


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
