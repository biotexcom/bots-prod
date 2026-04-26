"""Pure history-view helpers — session segmentation + event-line formatting.

Phase S7. No I/O. Used by `render/sub_history.py`.

Session segmentation rules (per `docs/potential/history.md` §"Связь между
циклами разных trainee"):
  - Each `added_to_pipeline` opens a new session.
  - `contact_returned_to_queue` / `contact_archived` / `contact_joined_program`
    / `contact_not_joined_program` close the current session.
  - PM-S7-5: a leading event that is NOT `added_to_pipeline` opens a synthetic
    session (logged WARN once per contact).
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import Final, Literal

import structlog

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.models.history import HistorySession

logger = structlog.get_logger(__name__)


_SESSION_END_TYPES: Final[frozenset[EventType]] = frozenset({
    EventType.CONTACT_RETURNED_TO_QUEUE,
    EventType.CONTACT_ARCHIVED,
    EventType.CONTACT_JOINED_PROGRAM,
    EventType.CONTACT_NOT_JOINED_PROGRAM,
})


def is_history_visible(events: Iterable[CandidateEvent]) -> bool:
    """True iff there is any event other than `added_to_pipeline`.

    Drives the `[📜 История]` button colour (`main-card.md`).
    Generator + any() — short-circuits on first non-added event.
    """
    return any(ev.event_type != EventType.ADDED_TO_PIPELINE for ev in events)


def build_session_segments(
    events: list[CandidateEvent],
    *,
    current_telegram_id: int,  # noqa: ARG001 — kept for signature stability; renderer applies the marker
) -> list[HistorySession]:
    """Walk events ASC, partition into HistorySession chunks. Pure."""
    if not events:
        return []

    sessions: list[HistorySession] = []
    current: list[CandidateEvent] = []
    head_synthetic = False
    head_trainee: int = events[0].created_by or 0
    head_start_event_id: int = events[0].id
    head_start_at: datetime = events[0].created_at

    if events[0].event_type != EventType.ADDED_TO_PIPELINE:
        head_synthetic = True
        logger.warning(
            "history_synthetic_session_head",
            contact_id=events[0].contact_id,
            first_event_id=events[0].id,
            first_event_type=events[0].event_type.value,
        )

    for ev in events:
        if ev.event_type == EventType.ADDED_TO_PIPELINE:
            # ADDED_TO_PIPELINE always opens a new session.
            if current:
                # Previous session ended without a formal close event -> open.
                sessions.append(
                    HistorySession(
                        trainee_telegram_id=head_trainee,
                        start_event_id=head_start_event_id,
                        end_event_id=None,
                        start_at=head_start_at,
                        end_at=current[-1].created_at,
                        is_synthetic=head_synthetic,
                        events=tuple(current),
                    ),
                )
                current = []
            head_synthetic = False
            head_trainee = ev.created_by or 0
            head_start_event_id = ev.id
            head_start_at = ev.created_at

        current.append(ev)

        if ev.event_type in _SESSION_END_TYPES:
            sessions.append(
                HistorySession(
                    trainee_telegram_id=head_trainee,
                    start_event_id=head_start_event_id,
                    end_event_id=ev.id,
                    start_at=head_start_at,
                    end_at=ev.created_at,
                    is_synthetic=head_synthetic,
                    events=tuple(current),
                ),
            )
            current = []
            head_synthetic = False
            head_trainee = 0
            head_start_event_id = -1
            head_start_at = ev.created_at  # placeholder until next ADDED_TO_PIPELINE

    if current:
        sessions.append(
            HistorySession(
                trainee_telegram_id=head_trainee,
                start_event_id=head_start_event_id,
                end_event_id=None,
                start_at=head_start_at,
                end_at=None,
                is_synthetic=head_synthetic,
                events=tuple(current),
            ),
        )
    return sessions


def format_event_line(
    event: CandidateEvent, *, lang: Literal["ru", "uz"],
) -> str:
    """Format ONE event into one line of bilingual history.

    Dispatch on event_type via HistoryTemplates.format. Imported lazily here
    to avoid import cycle (templates import _t which uses _lang_var which is
    a transitive concern of this module's caller).
    """
    from potential.features.potential_pipeline.templates.history import (
        HistoryTemplates,
    )
    return HistoryTemplates.format(event=event, lang=lang)
