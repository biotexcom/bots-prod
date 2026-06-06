"""Frozen value objects crossing the repo↔service↔adapter boundary."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal


@dataclass(frozen=True, slots=True)
class ManagerSeat:
    """A round-robin candidate: who, what name, last ad-lead assignment, load."""

    telegram_id: int
    pseudonym: str
    last_assigned_at: datetime | None
    assigned_count: int  # current status='assigned' rows this manager holds


@dataclass(frozen=True, slots=True)
class AdDedupMatch:
    """An existing live contact found by phone at submit time."""

    contact_id: int
    status: str
    assigned_pseudonym: str | None


type IntakeKind = Literal["created", "refreshed", "already_assigned", "skipped"]


@dataclass(frozen=True, slots=True)
class IntakeOutcome:
    """Result of a submit: what happened + which manager to name (if any).

    ``skipped`` = a deliberate no-op (existing/archived/trashed contact with
    ``has_ad=False``); ``contact_id`` then points at the matched row.
    """

    kind: IntakeKind
    contact_id: int
    manager_pseudonym: str | None

    def __post_init__(self) -> None:
        # A skip is a no-op: it never assigns, so it must never name a manager
        # to the applicant. Fail fast on the one illegal state with an
        # applicant-facing consequence rather than let it reach the screen.
        if self.kind == "skipped" and self.manager_pseudonym is not None:
            raise ValueError("skipped outcome must not carry a manager_pseudonym")
