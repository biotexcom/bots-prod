"""Verify PeriodKind and CokeKind enum values exist."""

from apps.potential.models.period_enums import CokeKind, PeriodKind


def test_period_kind_values() -> None:
    assert PeriodKind.EMPTY.value == "empty"
    assert PeriodKind.WAITING.value == "waiting"
    assert PeriodKind.STARTED.value == "started"
    assert PeriodKind.CANCELLED.value == "cancelled"


def test_coke_kind_values() -> None:
    assert CokeKind.EMPTY.value == "empty"
    assert CokeKind.ACTIVE.value == "active"
    assert CokeKind.FINISHED.value == "finished"
    assert CokeKind.STOPPED.value == "stopped"
