"""Verify PeriodKind and CokeKind enum values exist."""

from potential.models.period_enums import CokeKind, PeriodKind


def test_period_kind_values() -> None:
    assert PeriodKind.EMPTY == "empty"
    assert PeriodKind.WAITING == "waiting"
    assert PeriodKind.STARTED == "started"
    assert PeriodKind.CANCELLED == "cancelled"


def test_coke_kind_values() -> None:
    assert CokeKind.EMPTY == "empty"
    assert CokeKind.ACTIVE == "active"
    assert CokeKind.FINISHED == "finished"
    assert CokeKind.STOPPED == "stopped"
