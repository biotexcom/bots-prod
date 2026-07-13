"""Brain-dialog capture (conveyor-2 ф2, parent §4.20): the append-only store of
every brain conversation across every surface."""

from libs.llm.capture.model import (
    DialogMeta,
    DialogOutcome,
    TurnActor,
    TurnKind,
    TurnRow,
    party_for_surface,
)
from libs.llm.capture.recorder import DialogHandle, DialogRecorder
from libs.llm.capture.repo import BrainDialogsRepo

__all__ = [
    "BrainDialogsRepo",
    "DialogHandle",
    "DialogMeta",
    "DialogOutcome",
    "DialogRecorder",
    "TurnActor",
    "TurnKind",
    "TurnRow",
    "party_for_surface",
]
