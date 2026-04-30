"""coke_stop_flow: create_coke_stop_router (Phase S12 one-step)."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_a.coke_stop_flow import (
    CokeStopSG,
    create_coke_stop_router,
)


def test_router_has_name() -> None:
    router = create_coke_stop_router()
    assert router.name == "coke_stop_flow"


def test_router_registers_cancel_callback_handler() -> None:
    router = create_coke_stop_router()
    assert len(router.callback_query.handlers) == 1


def test_sg_only_has_waiting_input() -> None:
    assert hasattr(CokeStopSG, "waiting_input")
    assert not hasattr(CokeStopSG, "waiting_confirm")
    assert not hasattr(CokeStopSG, "waiting_manual")
    assert not hasattr(CokeStopSG, "waiting_manual_confirm")
