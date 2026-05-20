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


def test_verdict_ok_has_three_handlers() -> None:
    """S25 Bug 7: entry + calendar + cancel = 3 handlers."""
    router = create_verdict_ok_router()
    assert len(router.callback_query.handlers) == 3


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


def test_verdict_rejected_flow_has_3_callback_handlers() -> None:
    """S39: stage1_cancel + stage2_calendar_step + stage2_cancel = 3."""
    parent = create_verdict_rejected_flow_router()
    assert len(parent.callback_query.handlers) == 3


def test_verdict_rejected_states_group_two_states() -> None:
    """S39 compound flow: waiting_input (text) + waiting_date (calendar)."""
    names = {s.split(":")[-1] for s in VerdictRejectedSG.__state_names__}
    assert names == {"waiting_input", "waiting_date"}


def test_verdict_treatment_stage2_save_renders_main_card_not_sub_result() -> None:
    """S13 sub-scope B — stage 2 SAVE → main card. CANCEL → sub-analyses-result."""
    from pathlib import Path

    src = Path(
        "potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py",
    ).read_text()
    stage2_save_start = src.index("async def stage2_calendar_step(")
    stage2_save_end = src.index("# ===== Stage 2: CANCEL", stage2_save_start)
    stage2_save = src[stage2_save_start:stage2_save_end]
    assert "fire_and_forget_card_render" in stage2_save, (
        "S13 §5: stage2 SAVE must render main card"
    )
    assert "fire_and_forget_sub_analyses_result_render" not in stage2_save, (
        "S13 §5: stage2 SAVE must NOT render sub-analyses-result"
    )
    # CANCEL still renders sub-analyses-result.
    assert "fire_and_forget_sub_analyses_result_render" in src[stage2_save_end:], (
        "S13 §5: stage2 CANCEL must render sub-analyses-result"
    )
