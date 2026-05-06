"""Phase S15c2 — [❌ Не подходит] LLM text-input flow for donor verdict rejected.

Tests cover:
1. DonorVerdictRejectedSG has waiting_input for content-filter.
"""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_b.donor_verdict_rejected_flow import (  # noqa: E501
    DonorVerdictRejectedSG,
)


def test_sg_has_waiting_input() -> None:
    """DonorVerdictRejectedSG must have waiting_input for content-filter."""
    assert hasattr(DonorVerdictRejectedSG, "waiting_input")
    assert DonorVerdictRejectedSG.waiting_input.state is not None
