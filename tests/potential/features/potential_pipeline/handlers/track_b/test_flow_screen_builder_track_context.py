"""Drift-lock: every Track B flow MUST pass track_context
to make_flow_screen_builder."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_TRACK_B_DIR = Path("potential/features/potential_pipeline/handlers/track_b")

_EXPECTED_CONTEXTS: dict[str, str] = {
    "analyses_picker.py": "analyses",
    "analyses_submit.py": "analyses",
    "analyses_reschedule_flow.py": "analyses",
    "analyses_result_reschedule_flow.py": "analyses",
    "analyses_cancel_flow.py": "analyses",
    "treatment_prolong_flow.py": "treatment",
    "treatment_cancel_flow.py": "treatment",
    "verdict_treatment_flow.py": "doctor_1st",
    "verdict_rejected_flow.py": "doctor_1st",
    "donor_verdict_rejected_flow.py": "doctor_2nd",
    "donor_verdict_ok.py": "doctor_2nd",
    "treatment_done_picker.py": "treatment",
    "doctor_1st_entry_picker.py": "doctor_1st",
    "doctor_2nd_entry_picker.py": "doctor_2nd",
}

_PATTERN = re.compile(
    r"make_flow_screen_builder\(\s*"
    r"(?:track_context\s*=\s*[\"'](\w+)[\"'])?"
    r"\s*\)",
)


@pytest.mark.parametrize(
    ("filename", "expected_ctx"),
    list(_EXPECTED_CONTEXTS.items()),
    ids=list(_EXPECTED_CONTEXTS.keys()),
)
def test_track_context_present(filename: str, expected_ctx: str) -> None:
    path = _TRACK_B_DIR / filename
    if not path.exists():
        pytest.skip(f"{filename} does not exist (may have been deleted)")
    src = path.read_text()
    matches = _PATTERN.findall(src)
    assert matches, (
        f"{filename}: make_flow_screen_builder() called without track_context"
    )
    for ctx in matches:
        assert ctx == expected_ctx, (
            f"{filename}: expected track_context={expected_ctx!r}, got {ctx!r}"
        )
