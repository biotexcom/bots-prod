"""Phase S39/S50 — compound verdict_rejected_flow behavioral tests."""

from __future__ import annotations

from pathlib import Path

from apps.potential.features.potential_pipeline.handlers.track_b.verdict_rejected_flow import (  # noqa: E501
    VerdictRejectedSG,
)


def test_sg_has_waiting_date() -> None:
    assert hasattr(VerdictRejectedSG, "waiting_input")
    assert hasattr(VerdictRejectedSG, "waiting_llm_review")
    assert hasattr(VerdictRejectedSG, "waiting_date")


def test_stage2_calls_global_stop_not_record_verdict() -> None:
    """Stage 2 must call global_stop, not record_verdict_rejected."""
    src = Path(
        "apps/potential/features/potential_pipeline/handlers/track_b/verdict_rejected_flow.py",
    ).read_text()
    stage2_start = src.index("async def stage2_calendar_step(")
    stage2_end = src.index("async def stage2_cancel(", stage2_start)
    stage2 = src[stage2_start:stage2_end]
    assert "global_stop_on_doctor_rejection" in stage2
    assert "record_verdict_rejected" not in stage2


def test_stage2_renders_main_card_not_sub_result() -> None:
    src = Path(
        "apps/potential/features/potential_pipeline/handlers/track_b/verdict_rejected_flow.py",
    ).read_text()
    stage2_start = src.index("async def stage2_calendar_step(")
    stage2_end = src.index("async def stage2_cancel(", stage2_start)
    stage2 = src[stage2_start:stage2_end]
    # Bug #1: SAVE re-posts the main card fresh (not an in-place sub render).
    assert "repost_main_card_fresh" in stage2
    assert "fire_and_forget_sub_analyses_result_render" not in stage2


def test_stage1_confirm_stash_has_doctor_event_id() -> None:
    """Stage 1 confirm must stash doctor_event_id for stage 2."""
    src = Path(
        "apps/potential/features/potential_pipeline/handlers/track_b/verdict_rejected_flow.py",
    ).read_text()
    confirm_start = src.index("async def stage1_confirm(")
    confirm_end = src.index("async def stage1_cancel(", confirm_start)
    confirm = src[confirm_start:confirm_end]
    assert "doctor_event_id=prev" in confirm


def test_stage2_validates_fsm_data() -> None:
    """Stage 2 must validate entity_id and doctor_event_id before global_stop."""
    src = Path(
        "apps/potential/features/potential_pipeline/handlers/track_b/verdict_rejected_flow.py",
    ).read_text()
    stage2_start = src.index("async def stage2_calendar_step(")
    stage2_end = src.index("async def stage2_cancel(", stage2_start)
    stage2 = src[stage2_start:stage2_end]
    assert "verdict_rejected_stage2_missing_fsm_data" in stage2
