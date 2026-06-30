"""period_cancel_flow: create_period_cancel_router (compound 2-stage)."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.handlers.track_a.period_cancel_flow import (  # noqa: E501
    PeriodCancelSG,
    create_period_cancel_router,
)


def test_router_has_name() -> None:
    router = create_period_cancel_router()
    assert router.name == "period_cancel_flow"


def test_router_registers_compound_callback_handlers() -> None:
    """Bug 1: compound 2-stage has 3 callback handlers on parent:
    stage1_cancel, stage2_calendar_step, stage2_cancel.
    """
    router = create_period_cancel_router()
    assert len(router.callback_query.handlers) == 4


def test_sg_has_waiting_input_and_cancel_date() -> None:
    assert hasattr(PeriodCancelSG, "waiting_input")
    assert hasattr(PeriodCancelSG, "waiting_cancel_date")
