"""analyses_picker router structure regression tests."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.handlers.track_b.analyses_picker import (  # noqa: E501
    AnalysesPickerSG,
    create_analyses_picker_router,
)


def test_router_has_expected_handler_count() -> None:
    """Parent router must include exactly the libs/flows entry handler +
    consumer's calendar-step + cancel handlers (3 callback_query handlers).
    """
    parent = create_analyses_picker_router()
    own = parent.callback_query.handlers
    # Parent's own handlers: 2 (calendar-step + cancel).
    assert len(own) == 2
    # Sub-router (libs/flows date_picker) registers 1 handler (entry).
    sub_routers = parent.sub_routers
    assert len(sub_routers) == 1
    sub_handlers = sub_routers[0].callback_query.handlers
    assert len(sub_handlers) == 1


def test_states_group_has_waiting_date() -> None:
    names = {s.split(":")[-1] for s in AnalysesPickerSG.__state_names__}
    assert "waiting_date" in names
