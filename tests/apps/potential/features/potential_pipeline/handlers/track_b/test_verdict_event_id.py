"""Drift-lock: verdict handlers MUST use card.doctor_1st.scheduled_event_id,
NOT submitted_event_id (S40 Bug 14)."""

from __future__ import annotations

from pathlib import Path

import pytest

_FILES = [
    "verdict_ok.py",
    "verdict_treatment_flow.py",
    "verdict_rejected_flow.py",
]

_TRACK_B_DIR = Path("apps/potential/features/potential_pipeline/handlers/track_b")


@pytest.mark.parametrize("filename", _FILES)
def test_no_submitted_event_id_in_verdict_handlers(filename: str) -> None:
    src = (_TRACK_B_DIR / filename).read_text()
    assert "submitted_event_id" not in src, (
        f"{filename} still reads submitted_event_id — "
        f"must use card.doctor_1st.scheduled_event_id (Bug 14)"
    )
