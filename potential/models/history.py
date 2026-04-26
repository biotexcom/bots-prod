"""History view dataclasses (Phase S7).

HistorySession — events within one trainee's pipeline cycle.
HistoryViewData — bundle returned by HistoryService.fetch_history.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from potential.models.candidate_event import CandidateEvent
    from potential.models.card_data import PotentialCardData


@dataclass(frozen=True, slots=True)
class HistorySession:
    """One trainee's working session over a contact.

    Bounded by added_to_pipeline (start) and contact_returned_to_queue /
    contact_archived / contact_joined_program / contact_not_joined_program (end).
    Open session = end_event_id is None (current cycle).
    """

    trainee_telegram_id: int  # taken from `created_by` of the start event
    start_event_id: int
    end_event_id: int | None
    start_at: datetime
    end_at: datetime | None
    is_synthetic: bool  # PM-S7-5: True when session lacks a leading added_to_pipeline
    events: tuple[CandidateEvent, ...]  # all events in the session, ASC order


@dataclass(frozen=True, slots=True)
class HistoryViewData:
    """HistoryService.fetch_history return type — card + resolved trainee names."""

    card: PotentialCardData
    trainee_names: dict[int, str]  # {telegram_id: pseudonym}
