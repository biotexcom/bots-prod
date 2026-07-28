"""The friction counter's PURE half — no DB, no clock, no imports upward.

It lives below both `journal.py` (the CLI that records a hit) and `store.py`
(the writer that folds it into a row) so the arrow points one way: `journal`
imports `store`, so `store` may not import `journal`. Both import THIS.
The names are re-exported by `journal.py`, which stays their documented home.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date

#: A friction row's hits only count inside this trailing window; an old,
#: never-recurring observation ages out instead of creeping to promotion.
FRICTION_WINDOW_DAYS = 60
#: Distinct-day hits that promote an EQUIPPED friction row to `open`
#: (the owner's «три срабатывания»). Recurrence of a FIXED defect is a
#: different lane and reopens at N=1 — do not unify the two (design G10).
PROMOTION_HITS = 3


@dataclass(frozen=True, slots=True)
class FrictionMerge:
    """The meta a friction hit produces, plus whether it counted."""

    meta: dict[str, object]
    counted: bool
    hits: int


def merge_friction_hit(
    meta: Mapping[str, object], *, today: date, evidence: str
) -> FrictionMerge:
    """Fold one friction hit into a row's meta — one hit per calendar DAY.

    Day-distinctness stops a single session triple-journaling itself to
    promotion, and needs no session id (no verified env var carries one into
    Bash). The evidence log keeps EVERY phrasing, so a row that conflated two
    real defects stays visible and splittable (under-group bias, §2.2).
    """
    day = today.isoformat()
    hit_days = [str(d) for d in _as_list(meta.get("hit_days"))]
    log = list(_as_list(meta.get("evidence_log")))

    counted = day not in hit_days
    if counted:
        hit_days.append(day)
    log.append({"date": day, "evidence": evidence})

    merged = dict(meta) | {
        "hit_days": hit_days,
        "evidence_log": log,
        "hits": len(hit_days),
    }
    return FrictionMerge(meta=merged, counted=counted, hits=len(hit_days))


def _as_list(value: object) -> list[object]:
    """Read a meta list defensively — absent or malformed reads as empty."""
    return list(value) if isinstance(value, list) else []
