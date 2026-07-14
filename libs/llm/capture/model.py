"""Vocabularies + per-dialog metadata for the brain-dialog capture store
(conveyor-2 ф2, parent §4.20). Stored values are plain text in the DB (D4);
in code they are StrEnums so a typo is a type error and extension = adding a
member. Reserved §4.20 kinds (button_tap / confirm_screen / edit /
silent_pass) are NOT emitted in v1 — additive text values later."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, NamedTuple

from libs.models.enums import Surface


class TurnRow(NamedTuple):
    """One turn's insertable columns — the repo arg-bundle for insert_turn."""

    dialog_id: int
    seq: int
    actor: str
    actor_id: int | None
    kind: str
    payload: dict[str, Any]


class TurnKind(StrEnum):
    """What one recorded turn is (§4.20 v1 kinds; reserved kinds arrive later)."""

    MESSAGE = "message"  # a prompt entering the model
    BRAIN_REPLY = "brain_reply"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    ERROR = "error"


class DialogOutcome(StrEnum):
    """A dialog's terminal verdict (`abandoned` is DERIVED, never written)."""

    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    ERROR = "error"
    ANSWERED = "answered"  # automint one-shots
    # 'abandoned' is DERIVED (outcome IS NULL AND ended_at IS NULL), never
    # written — no sweep job by design (4.2).


class TurnActor(StrEnum):
    """Who produced a turn: a human party, the brain, or code."""

    MANAGER = "manager"
    LAB = "lab"
    DOCTOR = "doctor"
    BRAIN = "brain"
    CODE = "code"


_PARTY_FOR_SURFACE: dict[Surface, str] = {
    Surface.MANAGER_ANALYSES: "manager",
    Surface.TREATMENT: "manager",
    Surface.QA: "manager",
    Surface.LAB_OPERATOR: "lab",
    Surface.DOCTOR_OPERATOR: "doctor",
    Surface.DOCUMENT_READER: "code",
}


def party_for_surface(surface: Surface) -> str:
    """Default §4.20 party for an autominted dialog. A frame passes an
    explicit party instead (lab_1/lab_2 arrive that way later — additive)."""
    return _PARTY_FOR_SURFACE[surface]


@dataclass(frozen=True, slots=True)
class DialogMeta:
    """Everything the recorder needs to open (find-or-create) one dialog.

    `dialog_key` is the frame's per-dialog process key (None → initiator_id):
    the lab dialog is keyed by its topic (send_id / -lab_id). The open-handle
    registry keys on `(surface, dialog_key, initiator_id)` (ф3 Variant A) — the
    initiator id (the operator, on a lab topic) makes two operators in ONE topic
    distinct dialogs, so operator A's ✅ can only ever close A's own dialog."""

    surface: Surface
    party: str
    flow_run_id: str
    initiator_id: int
    dialog_key: int | None = None
    contact_id: int | None = None
    context: Mapping[str, Any] = field(default_factory=dict)

    @property
    def registry_key(self) -> tuple[str, int, int]:
        key = self.dialog_key if self.dialog_key is not None else self.initiator_id
        return (self.surface.value, key, self.initiator_id)
