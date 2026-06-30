from __future__ import annotations

from apps.potential.features.potential_pipeline.handlers.track_d.flight_reschedule_flow import (  # noqa: E501
    create_flight_reschedule_router,
)
from apps.potential.features.potential_pipeline.handlers.track_d.states import (
    FlightRescheduleSG,
)


def test_flight_reschedule_router_created() -> None:
    router = create_flight_reschedule_router()
    assert router.name == "flight_reschedule_flow"


def test_flight_reschedule_sg_has_two_states() -> None:
    assert hasattr(FlightRescheduleSG, "waiting_input")
    assert hasattr(FlightRescheduleSG, "waiting_date")
    assert not hasattr(FlightRescheduleSG, "waiting_choice")
