"""Phase S39 — doctor 2nd entry picker unit tests."""
from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_b.doctor_2nd_entry_picker import (  # noqa: E501
    Doctor2ndEntryPickerSG,
    create_doctor_2nd_entry_picker_router,
)


def test_sg_has_waiting_date():
    assert hasattr(Doctor2ndEntryPickerSG, "waiting_date")


def test_router_name():
    router = create_doctor_2nd_entry_picker_router()
    assert router.name == "doctor_2nd_entry_picker"
