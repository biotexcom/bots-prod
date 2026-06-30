"""Treatment handlers router structure."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.handlers.track_b.treatment_cancel_flow import (  # noqa: E501
    TreatmentCancelSG,
    create_treatment_cancel_flow_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.treatment_done_picker import (  # noqa: E501
    create_treatment_done_router,
)
from apps.potential.features.potential_pipeline.handlers.track_b.treatment_prolong_flow import (  # noqa: E501
    TreatmentProlongSG,
    create_treatment_prolong_flow_router,
)


def test_treatment_done_has_handlers() -> None:
    router = create_treatment_done_router()
    assert len(router.callback_query.handlers) >= 3


def test_treatment_prolong_flow_has_4_callback_handlers() -> None:
    parent = create_treatment_prolong_flow_router()
    assert len(parent.callback_query.handlers) == 4


def test_treatment_prolong_states_group_one_step() -> None:
    names = {s.split(":")[-1] for s in TreatmentProlongSG.__state_names__}
    assert names == {
        "waiting_input",
        "waiting_normalizing",
        "waiting_llm_review",
        "waiting_end_date",
    }


def test_treatment_cancel_flow_has_4_callback_handlers() -> None:
    # Bug 3 (9b): compound 2-stage flow — stage1 confirm + cancel,
    # stage2 calendar + cancel.
    parent = create_treatment_cancel_flow_router()
    assert len(parent.callback_query.handlers) == 4


def test_treatment_cancel_states_group() -> None:
    names = {s.split(":")[-1] for s in TreatmentCancelSG.__state_names__}
    assert names == {
        "waiting_input",
        "waiting_normalizing",
        "waiting_llm_review",
        "waiting_date",
    }


def test_treatment_cancel_stage2_saves_with_cancel_date_and_reposts() -> None:
    from pathlib import Path

    src = Path(
        "apps/potential/features/potential_pipeline/handlers/track_b/treatment_cancel_flow.py",
    ).read_text()
    stage2_start = src.index("async def stage2_calendar_step(")
    stage2_end = src.index("async def stage2_cancel(", stage2_start)
    stage2 = src[stage2_start:stage2_end]
    # Bug 3 (9b): the picked date drives the close + SAVE re-posts the main card.
    assert "cancel_treatment_not_treated(" in stage2
    assert "cancel_date=chosen.date()" in stage2
    assert "repost_main_card_fresh" in stage2
    # The calendar title is the per-action prompt, not the generic one.
    assert "ActionPrompts.treatment_cancel_date()" in src
    # CANCEL restores the treatment sub-card.
    stage2_cancel = src[stage2_end:]
    assert "fire_and_forget_sub_treatment_render" in stage2_cancel


def test_treatment_prolong_stage2_save_renders_main_card_not_sub_treatment() -> None:
    from pathlib import Path

    src = Path(
        "apps/potential/features/potential_pipeline/handlers/track_b/treatment_prolong_flow.py",
    ).read_text()
    stage2_save_start = src.index("async def stage2_calendar_step(")
    stage2_save_end = src.index("async def stage2_cancel(", stage2_save_start)
    stage2_save = src[stage2_save_start:stage2_save_end]
    # Bug #1: SAVE re-posts the main card fresh (not an in-place sub render).
    assert "repost_main_card_fresh" in stage2_save
    assert "fire_and_forget_sub_treatment_render" not in stage2_save
    stage2_cancel_start = stage2_save_end
    stage2_cancel = src[stage2_cancel_start:]
    assert "fire_and_forget_sub_treatment_render" in stage2_cancel
