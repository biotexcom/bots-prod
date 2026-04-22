"""coke_start_picker: create_coke_start_router (S4b)."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_a.coke_start_picker import (
    CokeStartPickerSG,
    create_coke_start_router,
)


def test_router_has_name() -> None:
    router = create_coke_start_router()
    assert router.name == "coke_start_picker"


def test_router_registers_day_select_and_cancel() -> None:
    """S4b: parent router owns day-select + CANCEL via @inject."""
    router = create_coke_start_router()
    # Parent has 2 callback handlers: day-select + CANCEL.
    # Inner date_picker router has 1 (entry_filter match).
    assert len(router.callback_query.handlers) == 2


def test_sg_defines_waiting_date() -> None:
    assert hasattr(CokeStartPickerSG, "waiting_date")
