"""analyses_cancel_flow router structure regression (Phase S12 one-step)."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_b.analyses_cancel_flow import (  # noqa: E501
    AnalysesCancelSG,
    create_analyses_cancel_flow_router,
)


def test_router_has_cancel_callback_handler_only() -> None:
    parent = create_analyses_cancel_flow_router()
    assert len(parent.callback_query.handlers) == 1


def test_states_group_one_step() -> None:
    names = {s.split(":")[-1] for s in AnalysesCancelSG.__state_names__}
    assert names == {"waiting_input"}
