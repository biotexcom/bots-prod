"""Brain-dialog capture (conveyor-2 ф2, parent §4.20): the append-only store of
every brain conversation across every surface. `DialogRecorder`/`DialogHandle`
arrive in Task 3."""

from libs.llm.capture.model import (
    DialogMeta,
    DialogOutcome,
    TurnActor,
    TurnKind,
    party_for_surface,
)
from libs.llm.capture.repo import BrainDialogsRepo

__all__ = [
    "BrainDialogsRepo",
    "DialogMeta",
    "DialogOutcome",
    "TurnActor",
    "TurnKind",
    "party_for_surface",
]
