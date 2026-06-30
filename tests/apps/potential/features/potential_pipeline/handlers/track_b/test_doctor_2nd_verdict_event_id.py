"""Drift-lock: doctor_2nd verdict handlers MUST use card.doctor_2nd.scheduled_event_id,
NOT card.track_b.analysis_result_event_id (S45 Bug 1)."""

from __future__ import annotations

from pathlib import Path

import pytest

_FILES = [
    "sub_card_buttons.py",
    "donor_verdict_rejected_flow.py",
]

_TRACK_B_DIR = Path("apps/potential/features/potential_pipeline/handlers/track_b")


@pytest.mark.parametrize("filename", _FILES)
def test_no_analysis_result_event_id_in_doctor_2nd_handlers(filename: str) -> None:
    src = (_TRACK_B_DIR / filename).read_text()
    assert "analysis_result_event_id" not in src, (
        f"{filename} still reads analysis_result_event_id — "
        f"must use card.doctor_2nd.scheduled_event_id (S45 Bug 1)"
    )
