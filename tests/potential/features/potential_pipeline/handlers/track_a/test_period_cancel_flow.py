"""period_cancel_flow: create_period_cancel_router (Phase S12 one-step)."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_a.period_cancel_flow import (
    PeriodCancelSG,
    create_period_cancel_router,
)


def test_router_has_name() -> None:
    router = create_period_cancel_router()
    assert router.name == "period_cancel_flow"


def test_router_registers_cancel_callback_handler() -> None:
    """Phase S12 one-step: SAVE moved to a `@parent.message(SG.waiting_input,
    F.text)` handler; only CANCEL remains on `callback_query`. Inner libs/flows
    router contributes its entry handler via `include_router`.
    """
    router = create_period_cancel_router()
    assert len(router.callback_query.handlers) == 1


def test_sg_only_has_waiting_input() -> None:
    """Phase S12 — confirm/manual/manual_confirm states removed."""
    assert hasattr(PeriodCancelSG, "waiting_input")
    assert not hasattr(PeriodCancelSG, "waiting_confirm")
    assert not hasattr(PeriodCancelSG, "waiting_manual")
    assert not hasattr(PeriodCancelSG, "waiting_manual_confirm")
