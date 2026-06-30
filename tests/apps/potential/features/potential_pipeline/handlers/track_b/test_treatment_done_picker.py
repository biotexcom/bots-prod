"""treatment_done_picker — calendar picker router structure."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.handlers.track_b.treatment_done_picker import (  # noqa: E501
    TreatmentDoneSG,
    create_treatment_done_router,
)


def test_states_group_has_waiting_date() -> None:
    names = {s.split(":")[-1] for s in TreatmentDoneSG.__state_names__}
    assert names == {"waiting_date"}


def test_router_has_entry_calendar_cancel() -> None:
    parent = create_treatment_done_router()
    cb_count = len(parent.callback_query.handlers)
    assert cb_count >= 3, "entry + calendar + cancel handlers"
