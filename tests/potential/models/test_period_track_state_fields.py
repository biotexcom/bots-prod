"""Verify PeriodTrackState has period_kind, coke_kind, and split full_* fields."""
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import PeriodTrackState


def test_default_period_kind() -> None:
    s = PeriodTrackState()
    assert s.period_kind == PeriodKind.EMPTY
    assert s.coke_kind == CokeKind.EMPTY


def test_period_full_fields_default_empty() -> None:
    s = PeriodTrackState()
    assert s.period_full_ru == ""
    assert s.period_full_uz == ""
    assert s.coke_full_ru == ""
    assert s.coke_full_uz == ""


def test_no_old_kind_field() -> None:
    s = PeriodTrackState()
    assert not hasattr(s, "kind")


def test_no_old_full_ru_field() -> None:
    s = PeriodTrackState()
    assert not hasattr(s, "full_ru")
    assert not hasattr(s, "full_uz")
