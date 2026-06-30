"""Task 11.2 — verify sub_treatment [📅 Продлить] enters compound flow directly.

No intermediate 2-button choice screen (S13 sub-scope C deleted in S14 Rule 12).
Entry click → TreatmentProlongSG.waiting_input → stage2 DatePicker.
"""

from __future__ import annotations

from apps.potential.features.potential_pipeline.handlers.track_b.treatment_prolong_flow import (  # noqa: E501
    TreatmentProlongSG,
    create_treatment_prolong_flow_router,
)


def test_sg_defines_compound_states() -> None:
    assert hasattr(TreatmentProlongSG, "waiting_input")
    assert hasattr(TreatmentProlongSG, "waiting_end_date")


def test_router_has_name() -> None:
    router = create_treatment_prolong_flow_router()
    assert router.name == "treatment_prolong_flow"


def test_direct_entry_no_choice_screen() -> None:
    """Entry includes text_input_llm sub-router (1 sub-router, no choice handlers)."""
    router = create_treatment_prolong_flow_router()
    assert len(router.sub_routers) == 1
    sub = router.sub_routers[0]
    assert sub.name.startswith("text_input_llm")


def test_parent_registers_stage_handlers() -> None:
    """Parent: stage1_input (msg) + stage1_cancel + stage2_calendar + stage2_cancel."""
    router = create_treatment_prolong_flow_router()
    assert len(router.message.handlers) == 1
    assert len(router.callback_query.handlers) == 4


# ---- smart-normalizer Part A: MODIFICATION passes the current treatment ----
# (the phase's headline fix for «предыдущее лечение стиралось»). Source-grep
# style mirrors test_verdict_treatment_merge_s39.py — stage1_input is nested
# inside the router factory, not directly invokable.

_FLOW_SRC = "apps/potential/features/potential_pipeline/handlers/track_b/treatment_prolong_flow.py"  # noqa: E501


def _stage1_slice() -> str:
    from pathlib import Path

    src = Path(_FLOW_SRC).read_text()
    stage1 = src[src.index("async def stage1_input(") :]
    return stage1[: stage1.index("@parent.callback_query")]


def test_prolong_guard_checks_treatment_active_and_full_ru() -> None:
    """existing_text is set ONLY for an ACTIVE treatment with a full_ru text."""
    stage1 = _stage1_slice()
    assert "TrackBStageKind.ACTIVE" in stage1
    assert "card.treatment.full_ru" in stage1


def test_prolong_passes_existing_text_and_modification_action() -> None:
    """start_cli_normalization receives the current treatment + the
    MODIFICATION action key — dropping either silently reintroduces the
    erased-treatment bug."""
    stage1 = _stage1_slice()
    assert "existing_text=existing_text" in stage1
    assert 'event_context="treatment modification"' in stage1
