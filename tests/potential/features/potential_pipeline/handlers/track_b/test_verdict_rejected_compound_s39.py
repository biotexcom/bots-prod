"""Phase S39 — compound verdict_rejected_flow has waiting_date state."""
from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_b.verdict_rejected_flow import (  # noqa: E501
    VerdictRejectedSG,
)


def test_sg_has_waiting_date():
    assert hasattr(VerdictRejectedSG, "waiting_input")
    assert hasattr(VerdictRejectedSG, "waiting_date")
