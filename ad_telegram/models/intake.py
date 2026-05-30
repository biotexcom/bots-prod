"""Frozen value objects crossing the repo↔service↔handler boundary."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal


@dataclass(frozen=True, slots=True)
class ManagerSeat:
    """A round-robin candidate: who, what name, last ad-lead assignment."""

    telegram_id: int
    pseudonym: str
    last_assigned_at: datetime | None


@dataclass(frozen=True, slots=True)
class AdDedupMatch:
    """An existing live contact found by phone at submit time."""

    contact_id: int
    status: str
    assigned_pseudonym: str | None


type IntakeKind = Literal["created", "refreshed", "already_assigned"]


@dataclass(frozen=True, slots=True)
class IntakeOutcome:
    """Result of a submit: what happened + which manager to name (if any)."""

    kind: IntakeKind
    contact_id: int
    manager_pseudonym: str | None
