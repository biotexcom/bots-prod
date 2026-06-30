"""Bug 8: every text-input SG has a waiting_normalizing busy state distinct
from the waiting_llm_review confirm card.

The full content-rule wiring (busy → «дождитесь ответа», confirm card →
«используйте кнопки меню») is drift-locked in
tests/libs/middleware/test_content_filter_drift.py.
"""

from __future__ import annotations

from aiogram.fsm.state import State

from apps.potential.features.potential_pipeline.handlers.track_c.states import (
    OtherCancelSG,
)


def test_every_text_input_sg_has_waiting_normalizing() -> None:
    assert isinstance(OtherCancelSG.waiting_normalizing, State)
    # Distinct from the confirm card.
    assert (
        OtherCancelSG.waiting_normalizing.state
        != OtherCancelSG.waiting_llm_review.state
    )
