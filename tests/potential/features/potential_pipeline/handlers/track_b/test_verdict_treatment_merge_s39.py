"""Phase S39 — merge format test for treatment verdict flow.

Verifies the actual handler code constructs merge format when treatment is ACTIVE.
"""
from __future__ import annotations

from pathlib import Path


def test_merge_guard_checks_treatment_active_and_full_ru():
    """Handler must check BOTH treatment.kind==ACTIVE AND treatment.full_ru."""
    src = Path(
        "potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py",
    ).read_text()
    stage1 = src[src.index("async def stage1_input(") :]
    stage1 = stage1[: stage1.index("ctx = await normalize_text_input")]
    assert "TrackBStageKind.ACTIVE" in stage1
    assert "merge_card.treatment.full_ru" in stage1


def test_merge_uses_model_copy_not_direct_assignment():
    """Handler must use model_copy, not direct msg.text assignment (frozen model)."""
    src = Path(
        "potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py",
    ).read_text()
    stage1 = src[src.index("async def stage1_input(") :]
    stage1 = stage1[: stage1.index("ctx = await normalize_text_input")]
    assert "model_copy" in stage1
    assert "msg.text =" not in stage1.replace("msg.text or", "")


def test_merge_format_contains_markers():
    """Merge string must contain ---EXISTING--- and ---NEW--- markers."""
    src = Path(
        "potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py",
    ).read_text()
    stage1 = src[src.index("async def stage1_input(") :]
    stage1 = stage1[: stage1.index("ctx = await normalize_text_input")]
    assert "---EXISTING---" in stage1
    assert "---NEW---" in stage1
