"""period_reschedule_picker: create_period_reschedule_router (S4b)."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_a.period_reschedule_picker import (  # noqa: E501
    PeriodReschedulePickerSG,
    create_period_reschedule_router,
)


def test_router_has_name() -> None:
    router = create_period_reschedule_router()
    assert router.name == "period_reschedule_picker"


def test_router_registers_day_select_and_cancel() -> None:
    """S4b: parent router owns day-select + CANCEL via @inject."""
    router = create_period_reschedule_router()
    assert len(router.callback_query.handlers) == 2


def test_sg_defines_waiting_date() -> None:
    assert hasattr(PeriodReschedulePickerSG, "waiting_date")
