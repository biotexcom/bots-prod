"""Shim — the core moved to services/track_state/effective_program.py (Part B).

Keeps the old `Contact`-based signature so the ~15 render call sites stay
untouched; services may now import the core without the render-layer cycle.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from potential.services.track_state.effective_program import (
    compute_effective_program as _compute_by_value,
)
from potential.services.track_state.effective_program import (
    latest_donor_verdict,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

    from libs.models.contact import Contact
    from potential.models.candidate_event import CandidateEvent

__all__ = ["compute_effective_program", "latest_donor_verdict"]


def compute_effective_program(
    contact: Contact, events: Iterable[CandidateEvent]
) -> str | None:
    return _compute_by_value(contact.program_type, events)
