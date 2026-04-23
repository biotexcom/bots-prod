"""Treatment handlers (retake / prolong_flow / cancel_flow) router structure."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_b.treatment_cancel_flow import (  # noqa: E501
    TreatmentCancelSG,
    create_treatment_cancel_flow_router,
)
from potential.features.potential_pipeline.handlers.track_b.treatment_prolong_flow import (  # noqa: E501
    TreatmentProlongSG,
    create_treatment_prolong_flow_router,
)
from potential.features.potential_pipeline.handlers.track_b.treatment_retake_picker import (  # noqa: E501
    create_treatment_retake_router,
)


def test_treatment_retake_has_one_handler() -> None:
    router = create_treatment_retake_router()
    assert len(router.callback_query.handlers) == 1


def test_treatment_prolong_flow_has_4_handlers() -> None:
    parent = create_treatment_prolong_flow_router()
    own = parent.callback_query.handlers
    # stage1_save + stage1_cancel + stage2_calendar_step + stage2_cancel = 4.
    assert len(own) == 4


def test_treatment_prolong_states_group_has_5_states() -> None:
    names = {s.split(":")[-1] for s in TreatmentProlongSG.__state_names__}
    assert names == {
        "waiting_input",
        "waiting_confirm",
        "waiting_manual",
        "waiting_manual_confirm",
        "waiting_end_date",
    }


def test_treatment_cancel_flow_has_save_and_cancel() -> None:
    parent = create_treatment_cancel_flow_router()
    own = parent.callback_query.handlers
    assert len(own) == 2


def test_treatment_cancel_states_group_has_4_states() -> None:
    names = {s.split(":")[-1] for s in TreatmentCancelSG.__state_names__}
    assert names == {
        "waiting_input",
        "waiting_confirm",
        "waiting_manual",
        "waiting_manual_confirm",
    }
