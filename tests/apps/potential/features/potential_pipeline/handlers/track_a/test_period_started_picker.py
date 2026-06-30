"""Tests for PeriodStartedPickerSG calendar flow (S28 Bug #1)."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.handlers.track_a.period_started_picker import (  # noqa: E501
    PeriodStartedPickerSG,
    create_period_started_picker_router,
)


def test_router_has_name() -> None:
    router = create_period_started_picker_router()
    assert router.name == "period_started_picker"


def test_states_group_has_waiting_date() -> None:
    assert hasattr(PeriodStartedPickerSG, "waiting_date")
    assert PeriodStartedPickerSG.waiting_date.state is not None
