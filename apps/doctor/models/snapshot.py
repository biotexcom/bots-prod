"""Typed doctor-case snapshot (ф4 §4.10) — stored as `doctor_cases.snapshot jsonb`.

One `DoctorCaseSnapshot` per (girl, doctor) case. It records the delivery rounds
already posted into the doctor's personal topic: each `CaseRound` pins the
`send_id` that triggered it and the append-only `file_no` ordinals of every file
posted, so a topic rebuilt after a sweep re-posts every stored file with its
caption, in order — as individual messages (content-identical; the original
`sendMediaGroup` album grouping is not reconstructed). Frozen Pydantic;
immutable updates via `model_copy` at the repo boundary.
"""

from __future__ import annotations

from datetime import date  # runtime import: Pydantic resolves the annotation
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from apps.doctor.models.enums import ChosenKind, RoundKind
from libs.lab_link import LabLinkProgram


class FileRefEntry(BaseModel):
    """One posted file with its frozen append-only ordinal, for topic rebuild."""

    model_config = ConfigDict(frozen=True)

    file_no: int
    file_id: str
    kind: Literal["photo", "document", "video"]
    caption: str = ""


class CaseRound(BaseModel):
    """One delivery round posted for a `send_id` — its cards + file ordinals."""

    model_config = ConfigDict(frozen=True)

    no: int
    kind: RoundKind
    send_id: int
    board_card_message_id: int | None = None
    topic_card_message_id: int | None = None
    verdict_message_id: int | None = None  # ф5 fills
    # Written until f7; kept for persisted snapshots (read-both, db §19).
    chosen_kind: ChosenKind | None = None
    file_refs: list[FileRefEntry] = Field(default_factory=list)
    # fix-1 F2-27: the thread this round was fully re-posted into during a
    # topic rebuild. A resumed rebuild SKIPS a round already stamped for the
    # current thread instead of posting it twice. Additive (database.md §20).
    rebuilt_in_thread: int | None = None
    # fix-4 F2-11: the business day this round was DISPATCHED, stamped once at
    # `record_round`. Every card caption reads it back instead of asking the
    # business clock again, so a topic rebuilt weeks later still shows the day
    # the doctor got the files. `None` on snapshots written before fix-4
    # (read-both, database.md §19/§20) — those fall back to today, i.e. exactly
    # the old behaviour.
    dispatch_date: date | None = None


class ChecklistEntry(BaseModel):
    """One collected slot as the card's checklist remembers it (fix-4 F2-60).

    The label ALONE cannot be regrouped into the three blocks later: the
    label→kind table lives in `apps/lab`'s panel definitions and `apps/doctor`
    may not import it (architecture.md). So the kind is frozen here beside the
    label, at dispatch, while the `CollectedSet` is still in hand."""

    model_config = ConfigDict(frozen=True)

    label_ru: str
    kind: Literal["analysis", "ultrasound"]
    is_document: bool = False


class CaseHeader(BaseModel):
    """The case-surface constants a topic rebuild needs (photo, title, icon).

    Persisted once at first-round open so `ensure_topic` can
    re-post the pinned passport card + re-title the topic after a sweep, when the
    handler holds only a `case_id`. Additive on the snapshot (database.md §20)."""

    model_config = ConfigDict(frozen=True)

    # f9 §4.3: `None` on a question-born case — she reached the doctor through a
    # pre-entry question, before any passport was collected. Read-both: every
    # persisted snapshot still carries a `str` (database.md §19/§20).
    passport_file_id: str | None
    program: LabLinkProgram  # validated here, so the seam needs no cast
    girl_name: str
    passport_name: str | None = None
    manager: str | None = None
    checklist: list[str] = Field(default_factory=list)  # collected slot labels
    # fix-4 F2-60: the same labels WITH their kind, so a 📋 press can render the
    # three blocks (analyses / УЗИ / анкета). Additive (database.md §20); a
    # pre-fix-4 header carries `[]` and its `checklist` renders as one block —
    # exactly today's flat list. `checklist` stays written: the brain's STATE
    # line reads it (`services/verdict_context.py`).
    checklist_entries: list[ChecklistEntry] = Field(default_factory=list)


class PendingSurface(BaseModel):
    """fix-1 F2-27: surface steps already POSTED for a send whose round is
    not yet recorded — the resume memory a retried dispatch consults, so an
    anchor or board card is never posted twice (the 2000-message night)."""

    model_config = ConfigDict(frozen=True)

    thread_id: int | None = None
    topic_card_mid: int | None = None
    board_mid: int | None = None


class DoctorCaseSnapshot(BaseModel):
    """The full delivery history of one case — the topic-rebuild source."""

    model_config = ConfigDict(frozen=True)

    version: int = 1
    header: CaseHeader | None = None
    rounds: list[CaseRound] = Field(default_factory=list)
    pinned_message_ids: list[int] = Field(default_factory=list)
    # fix-1 F2-27 resume memory, keyed by str(send_id). Additive default {} —
    # every persisted snapshot parses unchanged (database.md §20).
    pending_surfaces: dict[str, PendingSurface] = Field(default_factory=dict)
    # True between the START of a topic rebuild and its completion: a crash
    # leaves it set, so the next ensure_topic resumes instead of taking the
    # cheap touch path (F2-27 third live example).
    rebuild_pending: bool = False
    # f9 §4.3: the question-stage surfaces. The doctor side cannot read
    # candidate_events, so the glyph is STAMPED at each transition (❓ → 🟢/🔴/🚫)
    # and cleared at dispatch — it is the rebuild's title source.
    question_board_mid: int | None = None
    question_card_mid: int | None = None
    question_glyph: str | None = None
    # fix-4 F2-11: the day the question was ASKED — the question card's own
    # date, stamped at `open_question_surface`. Same read-both rule as
    # `CaseRound.dispatch_date`.
    question_ask_date: date | None = None

    @model_validator(mode="after")
    def _file_nos_are_unique(self) -> DoctorCaseSnapshot:
        """File numbers are per-case append-only ordinals frozen at capture
        (parent design §5.3) — a positional index would re-bind evidence to
        the wrong file, so an ordinal
        identifies ONE file for the life of the case. The doctor cites those
        numbers as verdict evidence (`evidence_file_nos`), so a duplicate would
        silently point his verdict at the wrong analysis. `next_file_no` can only
        keep that promise if the snapshot it reads is itself sound — a concurrent
        CAS merge is the way it could stop being. Fail at the boundary."""
        nos = [ref.file_no for rnd in self.rounds for ref in rnd.file_refs]
        if len(nos) != len(set(nos)):
            dupes = sorted({n for n in nos if nos.count(n) > 1})
            msg = f"file_no must be unique across the case — duplicated: {dupes}"
            raise ValueError(msg)
        return self


def round_for_send(snap: DoctorCaseSnapshot, send_id: int) -> CaseRound | None:
    """The round already recorded for `send_id`, or None (idempotent re-entry)."""
    for rnd in snap.rounds:
        if rnd.send_id == send_id:
            return rnd
    return None


def latest_round(snap: DoctorCaseSnapshot) -> CaseRound | None:
    """The most recently appended round, or None for a case with no rounds yet —
    «which round are we on» asked in ONE place (it was inlined at 8 call sites)."""
    return snap.rounds[-1] if snap.rounds else None


def next_file_no(snap: DoctorCaseSnapshot) -> int:
    """The next append-only file ordinal: max(existing) + 1, or 1 when empty."""
    existing = [ref.file_no for rnd in snap.rounds for ref in rnd.file_refs]
    return max(existing, default=0) + 1
