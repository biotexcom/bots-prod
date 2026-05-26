"""Task 11.2 — verify sub_treatment [📅 Продлить] enters compound flow directly.

No intermediate 2-button choice screen (S13 sub-scope C deleted in S14 Rule 12).
Entry click → TreatmentProlongSG.waiting_input → stage2 DatePicker.
"""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_b.treatment_prolong_flow import (  # noqa: E501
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
