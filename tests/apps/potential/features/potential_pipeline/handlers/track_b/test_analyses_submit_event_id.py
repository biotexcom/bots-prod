"""Drift-lock: analyses_submit MUST use card.analyses.appointment_event_id,
NOT card.track_b.appointment_event_id (S45 Bug 1 pattern)."""

from __future__ import annotations

from pathlib import Path


def test_no_monolith_appointment_event_id_in_analyses_submit() -> None:
    src = Path(
        "apps/potential/features/potential_pipeline/handlers/track_b/analyses_submit.py",
    ).read_text()
    assert "track_b.appointment_event_id" not in src, (
        "analyses_submit.py still reads track_b.appointment_event_id — "
        "must use card.analyses.appointment_event_id"
    )
