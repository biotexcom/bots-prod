"""register_all wires every Track B router on the parent."""

from __future__ import annotations

from aiogram import Router

from potential.features.potential_pipeline.handlers import register_all


def test_register_all_includes_all_track_b_routers() -> None:
    parent = Router(name="potential_pipeline")
    register_all(parent)

    sub_router_names = {r.name for r in parent.sub_routers}

    # S5 Track B routers expected in the tree.
    expected_track_b = {
        "track_b_sub_card_buttons",
        "analyses_submit",
        "verdict_ok",
        "analyses_picker",
        "analyses_reschedule_picker",
        "treatment_retake_picker",
        "analyses_cancel_flow",
        "verdict_treatment_flow",
        "verdict_rejected_flow",
        "treatment_prolong_flow",
        "treatment_cancel_flow",
    }
    missing = expected_track_b - sub_router_names
    assert not missing, f"Missing Track B routers: {missing}"


def test_register_all_keeps_track_a_routers() -> None:
    """Regression: S5 doesn't drop S4 Track A wiring."""
    parent = Router(name="potential_pipeline")
    register_all(parent)

    sub_router_names = {r.name for r in parent.sub_routers}
    expected_track_a = {
        "potential_pipeline_track_a_sub_buttons",
        "coke_start_picker",
        "period_reschedule_picker",
        "period_waiting_picker",
        "period_cancel_flow",
        "coke_stop_flow",
    }
    missing = expected_track_a - sub_router_names
    assert not missing, f"S5 dropped S4 routers: {missing}"
