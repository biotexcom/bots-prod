"""Treatment handlers router structure (Phase S12 one-step)."""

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


def test_treatment_prolong_flow_has_3_callback_handlers() -> None:
    """Phase S12: stage1_cancel + stage2_calendar_step + stage2_cancel = 3.
    stage1 input is now `@parent.message`, not `callback_query`.
    """
    parent = create_treatment_prolong_flow_router()
    assert len(parent.callback_query.handlers) == 3


def test_treatment_prolong_states_group_one_step() -> None:
    names = {s.split(":")[-1] for s in TreatmentProlongSG.__state_names__}
    assert names == {"waiting_input", "waiting_end_date"}


def test_treatment_cancel_flow_has_cancel_callback_handler() -> None:
    parent = create_treatment_cancel_flow_router()
    assert len(parent.callback_query.handlers) == 1


def test_treatment_cancel_states_group_one_step() -> None:
    names = {s.split(":")[-1] for s in TreatmentCancelSG.__state_names__}
    assert names == {"waiting_input"}


def test_treatment_prolong_stage2_save_renders_main_card_not_sub_treatment() -> None:
    """S13 sub-scope B — stage 2 SAVE → main card render. CANCEL → sub-card."""
    from pathlib import Path

    src = Path(
        "potential/features/potential_pipeline/handlers/track_b/treatment_prolong_flow.py",
    ).read_text()
    # Find the stage2_calendar_step body
    stage2_save_start = src.index("async def stage2_calendar_step(")
    stage2_save_end = src.index("async def stage2_cancel(", stage2_save_start)
    stage2_save = src[stage2_save_start:stage2_save_end]
    assert "fire_and_forget_card_render" in stage2_save, (
        "S13: stage2 SAVE must render main card via fire_and_forget_card_render"
    )
    assert "fire_and_forget_sub_treatment_render" not in stage2_save, (
        "S13: stage2 SAVE must NOT render sub-treatment"
    )
    # CANCEL still renders sub-treatment
    stage2_cancel_start = stage2_save_end
    stage2_cancel = src[stage2_cancel_start:]
    assert "fire_and_forget_sub_treatment_render" in stage2_cancel, (
        "S13: stage2 CANCEL must render sub-treatment (source surface)"
    )
