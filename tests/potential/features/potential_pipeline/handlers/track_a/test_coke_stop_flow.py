"""coke_stop_flow: create_coke_stop_router (S4b)."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_a.coke_stop_flow import (
    CokeStopSG,
    create_coke_stop_router,
)


def test_router_has_name() -> None:
    router = create_coke_stop_router()
    assert router.name == "coke_stop_flow"


def test_router_registers_save_and_cancel() -> None:
    """S4b: parent router registers SAVE (both confirm states via OR) + CANCEL."""
    router = create_coke_stop_router()
    assert len(router.callback_query.handlers) == 2


def test_sg_defines_all_four_states() -> None:
    assert hasattr(CokeStopSG, "waiting_input")
    assert hasattr(CokeStopSG, "waiting_confirm")
    assert hasattr(CokeStopSG, "waiting_manual")
    assert hasattr(CokeStopSG, "waiting_manual_confirm")
