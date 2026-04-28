"""Phase S11 — compute_sort_key per spec §9.1 pseudocode.

Pure function. Returns a 4-tuple usable as key for `sorted()`. PM-S11-5:
final tuple element is `-row.id` so ties are TOTAL and sort is stable.
"""

from __future__ import annotations

from datetime import date

from potential.models.enums import PriorityGroup
from potential.models.list_page import CandidateRow
from potential.services.track_state.priority import (
    days_to_event_zero,
    pick_hottest_track,
)


def compute_sort_key(row: CandidateRow, today: date) -> tuple[int, int, float, int]:
    """Return `(group_order, within_group_key, -pipeline_ts, -id)`.

    `group_order` derives from `priority_group` (already computed on the row).
    `within_group_key` differs per group:
      - WAITING_PERIOD/COKE/ANALYSES/TREATMENT/OTHER: hottest track's
        `days_to_event_zero` (negative = overdue first).
      - NEW: 0 (sub-sorted by `-pipeline_ts`).
      - IDLE: TODO(s11+) when `idle_days` is added to CandidateRow, switch to
        `within = -row.idle_days` for true "longest-paused first" ordering.
        Currently uses 0 (falls back to `-pipeline_ts`).
      - REJECTED/NOT_JOINED: smaller `final_days` first (newer finals on top).
    """
    group = row.priority_group
    pipeline_ts = -row.pipeline_added_at.timestamp()
    id_breaker = -row.id

    if group in (
        PriorityGroup.WAITING_PERIOD,
        PriorityGroup.COKE,
        PriorityGroup.ANALYSES,
        PriorityGroup.TREATMENT,
        PriorityGroup.OTHER,
    ):
        hottest = pick_hottest_track(row, today)
        within = 0
        if hottest is not None:
            track = (row.track_a, row.track_b, row.track_c)[int(hottest)]
            within = days_to_event_zero(track, today)
        return (int(group), within, pipeline_ts, id_breaker)

    if group == PriorityGroup.IDLE:
        return (int(group), 0, pipeline_ts, id_breaker)

    if group in (PriorityGroup.REJECTED, PriorityGroup.NOT_JOINED):
        if row.final is not None:
            within = (today - row.final.at).days
            return (int(group), within, pipeline_ts, id_breaker)
        return (int(group), 0, pipeline_ts, id_breaker)

    return (int(group), 0, pipeline_ts, id_breaker)
