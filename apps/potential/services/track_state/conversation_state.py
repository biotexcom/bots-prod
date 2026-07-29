"""The conversation fold (fix-2 design §4.6) — correspondence as an EVENT fold.

A conversation between the manager and ONE performer (the lab, the first doctor,
the second doctor) is derived from the girl's `candidate_events`; there is no
conversations table (D6 — a second source of truth beside the event lane
inevitably drifts). The messages are already events: `LAB_MESSAGE` /
`DOCTOR_MESSAGE`, both directions.

[Прочитано] appends `CONVERSATION_READ {performer, up_to_event_id}` and the
conversation starts FRESH from the next message (owner: «если прочитано —
начинается всё заново»). Old rounds live only in the DB and the brain's memory.

The read watermark is strictly PER PERFORMER — a lab read must never close a
doctor thread (grill §5.1). It is the MAX of two sources so live girls keep
their history on ship day (C13): the legacy `PARTNER_MESSAGES_SEEN` pass
(`fold.unread_partner_message_events`, reused verbatim) and this performer's
latest `CONVERSATION_READ`. New writes stop emitting the legacy event; it stays
readable forever (`database.md` §20).
"""

from __future__ import annotations

import contextlib
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from apps.potential.models.enums import EventType
from apps.potential.services.track_state.fold import unread_partner_message_events
from apps.potential.services.track_state.question_state import (
    QuestionPerformer,
    _performer_of,
)

if TYPE_CHECKING:
    from apps.potential.models.candidate_event import CandidateEvent

_TEXT_KEYS = ("text_ru", "text_uz")

# A file whose kind was never stamped renders as the honest generic (C22).
DEFAULT_FILE_KIND = "document"


class ConversationPerformer(StrEnum):
    """WHO the manager is corresponding with.

    Deliberately a separate enum from `QuestionPerformer` even though the
    members match today: a question is a formal, gated, one-at-a-time thing,
    while a conversation is just words. A future performer may converse without
    ever holding a question.
    """

    LAB = "lab"
    DOCTOR_1ST = "doctor_1st"
    DOCTOR_2ND = "doctor_2nd"


@dataclass(frozen=True, slots=True)
class ConversationItem:
    """One message in a thread, either direction."""

    event_id: int
    incoming: bool  # direction != "manager" — a counterpart wrote it
    author_name: str  # payload `sender_name`, "" when absent
    text: str
    file_ids: tuple[str, ...]
    file_kinds: tuple[str, ...]  # same index as file_ids, padded (C22)

    def __post_init__(self) -> None:
        # Fail at the FOLD, not a render later: the two parallel tuples are
        # one C22 contract, and the renderer zips them strict (post-work type
        # review — the divergence used to surface one layer too late).
        if len(self.file_ids) != len(self.file_kinds):
            raise ValueError(
                f"file_kinds must pad to file_ids: "
                f"{len(self.file_kinds)} != {len(self.file_ids)}"
            )


@dataclass(frozen=True, slots=True)
class Conversation:
    """One performer's CURRENT round — everything after his read watermark."""

    items: tuple[ConversationItem, ...] = ()

    @property
    def unseen_count(self) -> int:
        """Derived, never stored — a hand-built round cannot disagree with
        its own items (post-work type review)."""
        return sum(1 for i in self.items if i.incoming)


@dataclass(frozen=True, slots=True)
class ConversationState:
    """Every performer's current round, folded once per card render."""

    by_performer: Mapping[ConversationPerformer, Conversation] = field(
        default_factory=dict
    )

    def for_performer(self, performer: ConversationPerformer) -> Conversation:
        """This performer's current round, or an empty one when he has none."""
        return self.by_performer.get(performer, Conversation())


# Which event type and section carry each performer's messages.
_LANES: tuple[tuple[EventType, str], ...] = (
    (EventType.LAB_MESSAGE, "analyses"),
    (EventType.DOCTOR_MESSAGE, "doctor"),
)


def _text_of(payload: dict[str, Any]) -> str:
    for key in _TEXT_KEYS:
        val = str(payload.get(key) or "")
        if val:
            return val
    return ""


def _as_int(raw: object) -> int | None:
    """A JSONB payload value read as an int, or None when it is not one."""
    if isinstance(raw, bool) or not isinstance(raw, int | str):
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def _performer_of_event(ev: CandidateEvent) -> ConversationPerformer:
    """The performer a conversation message belongs to.

    The stamp wins (C14 — every writer knows the duty at write time). Legacy
    rows fall back to the question fold's own inference for question-bearing
    payloads, and finally to the lane default: LAB_MESSAGE → the lab,
    DOCTOR_MESSAGE → the first doctor (the same default `_performer_of` uses).
    """
    stamped = str(ev.payload.get("performer") or "")
    with contextlib.suppress(ValueError):
        return ConversationPerformer(stamped)
    if ev.event_type is EventType.LAB_MESSAGE:
        return ConversationPerformer.LAB
    question = ev.payload.get("question")
    if isinstance(question, dict):
        inferred = _performer_of(question)
        if inferred is not QuestionPerformer.LAB:
            return ConversationPerformer(inferred.value)
    return ConversationPerformer.DOCTOR_1ST


def _read_watermarks(
    events: list[CandidateEvent],
) -> dict[ConversationPerformer, int]:
    """Each performer's latest `CONVERSATION_READ.up_to_event_id`."""
    marks: dict[ConversationPerformer, int] = {}
    for ev in events:
        if ev.event_type is not EventType.CONVERSATION_READ:
            continue
        try:
            performer = ConversationPerformer(str(ev.payload.get("performer") or ""))
        except ValueError:
            continue  # an unknown performer never hides anything
        up_to = _as_int(ev.payload.get("up_to_event_id"))
        if up_to is not None:
            marks[performer] = max(marks.get(performer, 0), up_to)
    return marks


def _item_of(ev: CandidateEvent) -> ConversationItem:
    raw_ids = ev.payload.get("file_ids") or []
    file_ids = tuple(str(f) for f in raw_ids)
    raw_kinds = [str(k) for k in (ev.payload.get("file_kinds") or [])]
    # C22: kinds are additive, so legacy rows have none and short lists are
    # padded — the renderer must never index past the end.
    kinds = tuple(
        raw_kinds[i] if i < len(raw_kinds) else DEFAULT_FILE_KIND
        for i in range(len(file_ids))
    )
    return ConversationItem(
        event_id=ev.id,
        incoming=ev.payload.get("direction") != "manager",
        author_name=str(ev.payload.get("sender_name") or "").strip(),
        text=_text_of(ev.payload),
        file_ids=file_ids,
        file_kinds=kinds,
    )


def _legacy_hidden_ids(events: list[CandidateEvent]) -> set[int]:
    """The legacy pass, verbatim: rows the old per-item bookkeeping already hid
    stay hidden (C13 — otherwise every read message resurfaces on ship day)."""
    hidden: set[int] = set()
    for event_type, section in _LANES:
        for direction in ("lab", "doctor"):
            unread_ids = {
                ev.id
                for ev in unread_partner_message_events(
                    events,
                    event_type=event_type,
                    direction=direction,
                    section=section,
                )
            }
            hidden |= {
                ev.id
                for ev in events
                if ev.event_type is event_type
                and ev.payload.get("direction") == direction
                and ev.payload.get("section") == section
                and ev.id not in unread_ids
            }
    return hidden


def compute_conversation_state(
    events: list[CandidateEvent],
) -> ConversationState:
    """Fold every performer's CURRENT conversation round out of the events."""
    marks = _read_watermarks(events)
    legacy_hidden = _legacy_hidden_ids(events)

    buckets: dict[ConversationPerformer, list[ConversationItem]] = {}
    lane_types = {event_type for event_type, _ in _LANES}
    for ev in sorted(events, key=lambda e: e.id):
        if ev.event_type not in lane_types:
            continue
        performer = _performer_of_event(ev)
        if ev.id <= marks.get(performer, 0):
            continue
        item = _item_of(ev)
        if item.incoming and ev.id in legacy_hidden:
            continue
        buckets.setdefault(performer, []).append(item)

    return ConversationState(
        by_performer={
            performer: Conversation(items=tuple(items))
            for performer, items in buckets.items()
        }
    )
