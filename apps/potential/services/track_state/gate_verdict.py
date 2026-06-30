"""Obzvon-gate per-contact verdict (pure).

A girl in the trainee's potential roster is "bad" iff she is fresh / idle /
overdue; clean otherwise. Reads the already-computed priority_group (NEW⟺fresh,
IDLE⟺idle; populated upstream by compute_priority_group) and the per-track date
helpers (track_days_to_event) so the gate never drifts from the list/card. Adds
ZERO new track logic — it only composes existing results into the verdict the
obzvon lock needs.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from apps.potential.models.enums import PriorityGroup
from apps.potential.models.list_page import CandidateRow
from apps.potential.services.track_state.priority import list_visible_tracks
from apps.potential.services.track_state.sort_key import track_days_to_event

GateVerdict = Literal["idle", "overdue", "fresh", "clean"]


def min_open_action_days(row: CandidateRow, today: date) -> int:
    """Smallest days-to-event across all ACTIVE tracks (negative = overdue).

    Only called for active rows (priority group is neither NEW nor IDLE), so
    `list_visible_tracks` is always non-empty here. An empty list would mean the
    NEW/IDLE-implies-no-visible-tracks invariant (compute_priority_group) broke —
    a genuine fold bug, NOT a corrupt-payload row. Raise a RuntimeError (which the
    per-contact `except (ValueError, KeyError)` in ObzvonGateService does NOT
    swallow) so it propagates to the error topic instead of an empty `min()`
    ValueError being misclassified as a skippable corrupt contact.
    """
    visible = list_visible_tracks(row)
    if not visible:
        raise RuntimeError(
            f"min_open_action_days on a row with no visible tracks (group="
            f"{row.priority_group!r}) — priority-group invariant broke"
        )
    return min(track_days_to_event(row, t, today) for t in visible)


def compute_gate_verdict(
    row: CandidateRow, today: date, entered_state_on: date
) -> GateVerdict:
    """fresh / idle / overdue / clean for one roster contact.

    NEW group ⟺ fresh cycle, IDLE group ⟺ no open action. An active group with
    any track due strictly before today is overdue; an action due TODAY (not yet
    closed) is still clean (the day is not over).

    Grace (owner rule): a girl who entered the fresh/idle state TODAY (Tashkent)
    does NOT lock обзвон — she is `clean` until the next Tashkent day. `overdue`
    is date-driven by the track due-date and is unaffected (a track due strictly
    before today is already "yesterday or earlier").
    """
    group = row.priority_group
    if group == PriorityGroup.NEW:
        return "fresh" if entered_state_on < today else "clean"
    if group == PriorityGroup.IDLE:
        return "idle" if entered_state_on < today else "clean"
    if min_open_action_days(row, today) < 0:
        return "overdue"
    return "clean"
