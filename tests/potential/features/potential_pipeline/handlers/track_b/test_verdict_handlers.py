"""Verdict handlers router structure (Phase S12 one-step)."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_b.verdict_ok import (
    create_verdict_ok_router,
)
from potential.features.potential_pipeline.handlers.track_b.verdict_rejected_flow import (  # noqa: E501
    VerdictRejectedSG,
    create_verdict_rejected_flow_router,
)
from potential.features.potential_pipeline.handlers.track_b.verdict_treatment_flow import (  # noqa: E501
    VerdictTreatmentSG,
    create_verdict_treatment_flow_router,
)


def test_verdict_ok_has_one_handler() -> None:
    router = create_verdict_ok_router()
    assert len(router.callback_query.handlers) == 1


def test_verdict_treatment_flow_has_3_callback_handlers() -> None:
    """Phase S12: stage1_cancel + stage2_calendar_step + stage2_cancel = 3
    callback handlers; stage1 input is now `@parent.message`.
    """
    parent = create_verdict_treatment_flow_router()
    assert len(parent.callback_query.handlers) == 3


def test_verdict_treatment_states_group_two_states() -> None:
    """Compound flow: waiting_input (text) + waiting_end_date (calendar)."""
    names = {s.split(":")[-1] for s in VerdictTreatmentSG.__state_names__}
    assert names == {"waiting_input", "waiting_end_date"}


def test_verdict_rejected_flow_has_cancel_callback_handler() -> None:
    parent = create_verdict_rejected_flow_router()
    assert len(parent.callback_query.handlers) == 1


def test_verdict_rejected_states_group_one_step() -> None:
    names = {s.split(":")[-1] for s in VerdictRejectedSG.__state_names__}
    assert names == {"waiting_input"}
