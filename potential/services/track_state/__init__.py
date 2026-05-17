"""Event-sourced track-state pure functions.

S2: all compute_track_* return EMPTY. S4-S6 extend. Finality + card_mode
are fully implemented here (architecture §5.2a/b).
"""

from potential.services.track_state.analysis import compute_track_b
from potential.services.track_state.card_mode import compute_card_mode
from potential.services.track_state.dif import compute_track_d
from potential.services.track_state.finality import FinalState, compute_finality
from potential.services.track_state.other import compute_track_c
from potential.services.track_state.period import (
    compute_coke,
    compute_period,
    compute_track_a,
)

__all__ = [
    "FinalState",
    "compute_card_mode",
    "compute_coke",
    "compute_finality",
    "compute_period",
    "compute_track_a",
    "compute_track_b",
    "compute_track_c",
    "compute_track_d",
]
