"""period_reschedule compound flow structure (Phase S14 Rule 11)."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_a.period_reschedule_flow import (
    PeriodRescheduleSG,
    create_period_reschedule_router,
)


def test_router_has_name() -> None:
    router = create_period_reschedule_router()
    assert router.name == "period_reschedule_flow"


def test_sg_defines_required_states() -> None:
    assert hasattr(PeriodRescheduleSG, "waiting_input")
    assert hasattr(PeriodRescheduleSG, "waiting_new_date")


def test_router_registers_handlers() -> None:
    """Parent owns: stage1_input (message) + stage1_cancel + stage2_calendar + stage2_cancel."""
    router = create_period_reschedule_router()
    assert len(router.message.handlers) == 1
    # 3 callback handlers: stage1_cancel + stage2_calendar + stage2_cancel.
    # Entry lives in the included text_input_llm sub-router.
    assert len(router.callback_query.handlers) == 3


def test_includes_text_input_llm_sub_router() -> None:
    router = create_period_reschedule_router()
    assert len(router.sub_routers) == 1
