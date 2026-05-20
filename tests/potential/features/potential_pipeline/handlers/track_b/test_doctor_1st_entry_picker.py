"""Phase S39 — doctor 1st entry picker unit tests."""
from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_b.doctor_1st_entry_picker import (  # noqa: E501
    Doctor1stEntryPickerSG,
    create_doctor_1st_entry_picker_router,
)


def test_sg_has_waiting_date():
    assert hasattr(Doctor1stEntryPickerSG, "waiting_date")


def test_router_name():
    router = create_doctor_1st_entry_picker_router()
    assert router.name == "doctor_1st_entry_picker"
