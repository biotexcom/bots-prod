"""Phase S39 — compound verdict_rejected_flow behavioral tests."""
from __future__ import annotations

from pathlib import Path

from potential.features.potential_pipeline.handlers.track_b.verdict_rejected_flow import (  # noqa: E501
    VerdictRejectedSG,
)


def test_sg_has_waiting_date():
    assert hasattr(VerdictRejectedSG, "waiting_input")
    assert hasattr(VerdictRejectedSG, "waiting_date")


def test_stage2_calls_global_stop_not_record_verdict():
    """Stage 2 must call global_stop, not record_verdict_rejected."""
    src = Path(
        "potential/features/potential_pipeline/handlers/track_b/verdict_rejected_flow.py",
    ).read_text()
    stage2_start = src.index("async def stage2_calendar_step(")
    stage2_end = src.index("# ===== Stage 2: CANCEL", stage2_start)
    stage2 = src[stage2_start:stage2_end]
    assert "global_stop_on_doctor_rejection" in stage2
    assert "record_verdict_rejected" not in stage2


def test_stage2_renders_main_card_not_sub_result():
    src = Path(
        "potential/features/potential_pipeline/handlers/track_b/verdict_rejected_flow.py",
    ).read_text()
    stage2_start = src.index("async def stage2_calendar_step(")
    stage2_end = src.index("# ===== Stage 2: CANCEL", stage2_start)
    stage2 = src[stage2_start:stage2_end]
    assert "fire_and_forget_card_render" in stage2
    assert "fire_and_forget_sub_analyses_result_render" not in stage2


def test_stage1_stash_has_doctor_event_id():
    """Stage 1 must stash doctor_event_id for stage 2."""
    src = Path(
        "potential/features/potential_pipeline/handlers/track_b/verdict_rejected_flow.py",
    ).read_text()
    stage1_start = src.index("async def on_input_stage1(")
    stage1_end = src.index("# ===== Stage 1: CANCEL", stage1_start)
    stage1 = src[stage1_start:stage1_end]
    assert "doctor_event_id=prev" in stage1


def test_stage2_validates_fsm_data():
    """Stage 2 must validate entity_id and doctor_event_id before global_stop."""
    src = Path(
        "potential/features/potential_pipeline/handlers/track_b/verdict_rejected_flow.py",
    ).read_text()
    stage2_start = src.index("async def stage2_calendar_step(")
    stage2_end = src.index("# ===== Stage 2: CANCEL", stage2_start)
    stage2 = src[stage2_start:stage2_end]
    assert "verdict_rejected_stage2_missing_fsm_data" in stage2
