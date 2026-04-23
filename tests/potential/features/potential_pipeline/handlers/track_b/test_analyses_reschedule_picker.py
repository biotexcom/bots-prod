"""analyses_reschedule_picker router structure regression tests."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_b.analyses_reschedule_picker import (  # noqa: E501
    AnalysesReschedulePickerSG,
    create_analyses_reschedule_router,
)


def test_router_has_expected_handler_count() -> None:
    parent = create_analyses_reschedule_router()
    own = parent.callback_query.handlers
    # Parent: calendar-step + cancel = 2.
    assert len(own) == 2
    sub_routers = parent.sub_routers
    assert len(sub_routers) == 1
    sub_handlers = sub_routers[0].callback_query.handlers
    # libs/flows date_picker registers entry handler.
    assert len(sub_handlers) == 1


def test_states_group_has_waiting_date() -> None:
    names = {s.split(":")[-1] for s in AnalysesReschedulePickerSG.__state_names__}
    assert "waiting_date" in names
