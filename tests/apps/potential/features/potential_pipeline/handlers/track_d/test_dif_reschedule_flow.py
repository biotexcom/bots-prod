from __future__ import annotations

from apps.potential.features.potential_pipeline.handlers.track_d.dif_reschedule_flow import (  # noqa: E501
    create_dif_reschedule_router,
)
from apps.potential.features.potential_pipeline.handlers.track_d.states import (
    DifRescheduleSG,
)


def test_dif_reschedule_router_created() -> None:
    router = create_dif_reschedule_router()
    assert router.name == "dif_reschedule_flow"


def test_dif_reschedule_sg_has_two_states() -> None:
    assert hasattr(DifRescheduleSG, "waiting_input")
    assert hasattr(DifRescheduleSG, "waiting_date")
    assert not hasattr(DifRescheduleSG, "waiting_choice")
