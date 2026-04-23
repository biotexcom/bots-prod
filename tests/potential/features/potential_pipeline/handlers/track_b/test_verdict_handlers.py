"""Verdict handlers (ok / treatment_flow / rejected_flow) router structure."""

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


def test_verdict_treatment_flow_has_4_handlers() -> None:
    parent = create_verdict_treatment_flow_router()
    own = parent.callback_query.handlers
    # stage1_save + stage1_cancel + stage2_calendar_step + stage2_cancel = 4.
    assert len(own) == 4


def test_verdict_treatment_states_group_has_5_states_inc_waiting_end_date() -> None:
    names = {s.split(":")[-1] for s in VerdictTreatmentSG.__state_names__}
    assert names == {
        "waiting_input",
        "waiting_confirm",
        "waiting_manual",
        "waiting_manual_confirm",
        "waiting_end_date",
    }


def test_verdict_rejected_flow_has_save_and_cancel() -> None:
    parent = create_verdict_rejected_flow_router()
    own = parent.callback_query.handlers
    assert len(own) == 2


def test_verdict_rejected_states_group_has_4_states() -> None:
    names = {s.split(":")[-1] for s in VerdictRejectedSG.__state_names__}
    assert names == {
        "waiting_input",
        "waiting_confirm",
        "waiting_manual",
        "waiting_manual_confirm",
    }
