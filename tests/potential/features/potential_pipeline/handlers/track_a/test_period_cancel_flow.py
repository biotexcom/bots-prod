"""period_cancel_flow: create_period_cancel_router (S4b)."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_a.period_cancel_flow import (
    PeriodCancelSG,
    create_period_cancel_router,
)


def test_router_has_name() -> None:
    router = create_period_cancel_router()
    assert router.name == "period_cancel_flow"


def test_router_registers_save_and_cancel() -> None:
    """S4b: parent router registers SAVE (both confirm states via OR) + CANCEL.

    Inner text_input_llm router has 3 handlers (entry + 2 EDIT transitions).
    Parent adds 2: SAVE and CANCEL.
    """
    router = create_period_cancel_router()
    assert len(router.callback_query.handlers) == 2


def test_sg_defines_all_four_states() -> None:
    assert hasattr(PeriodCancelSG, "waiting_input")
    assert hasattr(PeriodCancelSG, "waiting_confirm")
    assert hasattr(PeriodCancelSG, "waiting_manual")
    assert hasattr(PeriodCancelSG, "waiting_manual_confirm")
