"""DL-S15-1: analysis_donor_result MUST reference an analysis_result(verdict='ok').

Structural contract: the service method `record_donor_verdict` requires a
`previous_event_id` parameter. This test verifies the fold rejects donor events
that don't chain to an analysis_result(ok) in the current cycle.

Additionally, source-greps `record_donor_verdict` to confirm the
`previous_event_id` parameter is present — if someone removes it from the
service signature, this test fails.
"""

from __future__ import annotations

import ast
import inspect
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, TrackStateKind
from potential.services.analysis_service import AnalysisService
from potential.services.track_state.analysis import compute_track_b


def _ev(
    event_id: int,
    event_type: EventType,
    payload: dict[str, Any],
    when: datetime,
) -> CandidateEvent:
    return CandidateEvent.model_validate(
        {
            "id": event_id,
            "contact_id": 1,
            "event_type": event_type.value,
            "payload": payload,
            "created_at": when,
            "created_by": 8600100901,
        },
    )


def test_fold_ignores_donor_event_without_matching_analysis_ok() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-10", "is_retake": False},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 1,
                "submitted_at": "2026-05-10",
                "result_date": "2026-05-15",
            },
            datetime(2026, 5, 10, 10, tzinfo=UTC),
        ),
        _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 2, "verdict": "ok"},
            datetime(2026, 5, 15, 10, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.ANALYSIS_DONOR_RESULT,
            {
                "previous_event_id": 999,
                "verdict": "ok",
                "donor_expected_at": "2026-05-22",
            },
            datetime(2026, 5, 20, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(
        events,
        now=date(2026, 5, 22),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackStateKind.WAITING_DONOR_VERDICT


def test_service_signature_requires_previous_event_id() -> None:
    sig = inspect.signature(AnalysisService.record_donor_verdict)
    assert "previous_event_id" in sig.parameters


def test_service_source_passes_previous_event_id_to_payload() -> None:
    src_path = Path(inspect.getfile(AnalysisService))
    tree = ast.parse(src_path.read_text())
    for node in ast.walk(tree):
        is_target = (
            isinstance(node, ast.AsyncFunctionDef)
            and node.name == "record_donor_verdict"
        )
        if is_target:
            src = ast.dump(node)
            assert "previous_event_id" in src
            return
    raise AssertionError("record_donor_verdict not found in source")
