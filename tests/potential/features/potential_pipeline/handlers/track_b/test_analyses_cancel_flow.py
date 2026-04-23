"""analyses_cancel_flow router structure regression."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_b.analyses_cancel_flow import (  # noqa: E501
    AnalysesCancelSG,
    create_analyses_cancel_flow_router,
)


def test_router_has_save_and_cancel_handlers() -> None:
    parent = create_analyses_cancel_flow_router()
    own = parent.callback_query.handlers
    # Parent: SAVE + CANCEL = 2 handlers.
    assert len(own) == 2


def test_states_group_has_4_states() -> None:
    names = {s.split(":")[-1] for s in AnalysesCancelSG.__state_names__}
    assert names == {
        "waiting_input",
        "waiting_confirm",
        "waiting_manual",
        "waiting_manual_confirm",
    }
