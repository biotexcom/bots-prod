"""coke_stop_flow: create_coke_stop_router (compound 2-stage: text + DatePicker)."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.handlers.track_a.coke_stop_flow import (
    CokeStopSG,
    create_coke_stop_router,
)


def test_router_has_name() -> None:
    router = create_coke_stop_router()
    assert router.name == "coke_stop_flow"


def test_router_registers_callback_handlers() -> None:
    router = create_coke_stop_router()
    assert len(router.callback_query.handlers) == 4


def test_sg_has_two_states() -> None:
    assert hasattr(CokeStopSG, "waiting_input")
    assert hasattr(CokeStopSG, "waiting_new_date")
    assert not hasattr(CokeStopSG, "waiting_confirm")
    assert not hasattr(CokeStopSG, "waiting_manual")
    assert not hasattr(CokeStopSG, "waiting_manual_confirm")
