from pathlib import Path

import pytest

_RENDER = "apps/potential/features/potential_pipeline/render"

_OWN_FOLD_RENDERS = (
    "sub_analyses_waiting.py",
    "sub_treatment.py",
    "sub_donor_verdict.py",
)
_ACTIVE_CIRCLE_RENDERS = (
    "sub_analyses_waiting.py",
    "sub_period.py",
    "sub_other.py",
    "sub_treatment.py",
    "sub_dif.py",
    "sub_final_new.py",
)


@pytest.mark.parametrize("fname", _OWN_FOLD_RENDERS)
def test_track_b_subcards_do_not_read_track_b(fname: str) -> None:
    src = Path(f"{_RENDER}/{fname}").read_text()
    assert "card.track_b" not in src, f"{fname} must read its own per-stage fold"
    assert "state.appointment_date" not in src
    assert "state.treatment_end_date" not in src
    assert "state.donor_verdict_at" not in src


@pytest.mark.parametrize("fname", _ACTIVE_CIRCLE_RENDERS)
def test_active_subcards_use_active_circle_not_status_circle(fname: str) -> None:
    src = Path(f"{_RENDER}/{fname}").read_text()
    assert "active_circle(" in src
    assert "status_circle(" not in src
