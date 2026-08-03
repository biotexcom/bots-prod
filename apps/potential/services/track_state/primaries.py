"""compute_primaries — the cycle's PRIMARIES boundary (primary-and-transition §4.2).

One cycle has ONE set of primaries: the first panel the girl gives. The moment
her round's FIRST analysis is ACCEPTED the program stops being the manager's to
change — this fold is the ONE place that fact is derived, and both this phase's
gates and lab-topic-dialog block E read it (never a second counter, never a live
lab read).

Cycle-scoped: the fold RESETS on `ADDED_TO_PIPELINE` (the `fresh_cycle`
lifecycle precedent) — a girl re-entering потенциальные starts with a clean
program authority. Standing DOCTOR blocks do NOT reset; they live in
`effective_program` and are lifted only by a newer doctor ruling.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

import structlog

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.track_state.analysis import parse_iso_date

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class PrimariesState:
    """The cycle's primaries picture. `started` is the boundary both phases read."""

    started_on: date | None = None
    first_send_id: int | None = None
    accepted_send_ids: frozenset[int] = frozenset()
    last_accepted_send_id: int | None = None

    def __post_init__(self) -> None:
        # `compute_primaries` is the one producer; this keeps any future
        # hand-built instance (a factory, a backfill) honest about the
        # cross-field invariant the boundary stands on.
        if self.first_send_id is not None and (
            self.first_send_id not in self.accepted_send_ids
            or self.last_accepted_send_id is None
        ):
            raise ValueError("first_send_id demands a consistent accepted set")

    @property
    def started(self) -> bool:
        """The boundary. Keyed on the FIRST accepted send, never on the date — a
        malformed `accepted_on` must not leave the program wall open (C11)."""
        return self.first_send_id is not None


def _send_id(ev: CandidateEvent) -> int | None:
    """The accepted round's send id, or None on a damaged payload (the tolerant
    discipline `compute_analyses` uses — one bad row never blanks a card)."""
    # A missing key is a plain absence, so it needs no exception — that leaves
    # only `int()`'s own validation-as-parsing errors in the catch, and they
    # cannot arrive from anywhere else.
    raw = ev.payload.get("send_id")
    if raw is not None:
        try:
            return int(raw)
        except (TypeError, ValueError):
            pass  # falls through to the one warning below
    logger.warning(
        "primaries_payload_malformed", event_id=ev.id, contact_id=ev.contact_id
    )
    return None


def _day(ev: CandidateEvent) -> date | None:
    """The accepted day, best-effort — renders want it, the boundary does not."""
    try:
        return parse_iso_date(str(ev.payload.get("accepted_on")))
    except (ValueError, TypeError):
        logger.warning(
            "primaries_payload_malformed",
            event_id=ev.id,
            contact_id=ev.contact_id,
            field="accepted_on",
        )
        return None


def compute_primaries(events: Iterable[CandidateEvent]) -> PrimariesState:
    """Fold the cycle's accepted-analysis milestones into the boundary state."""
    started_on: date | None = None
    first_send_id: int | None = None
    last_send_id: int | None = None
    accepted: list[int] = []
    for ev in events:
        if ev.event_type is EventType.ADDED_TO_PIPELINE:
            started_on = first_send_id = last_send_id = None
            accepted = []
            continue
        if ev.event_type is not EventType.ANALYSIS_ACCEPTED:
            continue
        send_id = _send_id(ev)
        if send_id is None:
            continue
        if send_id not in accepted:
            accepted.append(send_id)
        last_send_id = send_id
        if first_send_id is None:
            first_send_id = send_id
            started_on = _day(ev)
    return PrimariesState(
        started_on=started_on,
        first_send_id=first_send_id,
        accepted_send_ids=frozenset(accepted),
        last_accepted_send_id=last_send_id,
    )
