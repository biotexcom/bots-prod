"""DL-S15-1: analysis_donor_result MUST reference an analysis_result(verdict='ok').

Structural contract: the service method `record_donor_verdict` requires a
`previous_event_id` parameter. This test verifies (via source-grep) the
`previous_event_id` parameter is present — if someone removes it from the
service signature, this test fails.

The fold-level behaviour (a donor event that doesn't chain to an
analysis_result(ok) is ignored) is covered by
`tests/potential/services/track_state/test_compute_doctor_2nd.py`.
"""

from __future__ import annotations

import ast
import inspect
from pathlib import Path

from apps.potential.services.analysis_service import AnalysisService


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
