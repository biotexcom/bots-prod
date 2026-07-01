from __future__ import annotations

import dataclasses

import pytest
from pydantic import ValidationError

from libs.core.errors import InfraError
from libs.llm.gemini.schema import (
    Finding,
    GeminiReviewError,
    GeminiSchemaError,
    ReviewInput,
    ReviewResult,
)


def _finding(**over: object) -> dict[str, object]:
    base: dict[str, object] = {
        "severity": "warning",
        "perspective": "consistency",
        "location": "§4.2",
        "claim": "x contradicts y",
        "evidence_quote": "the doc says x",
        "proposed_fix": "align x with y",
        "confidence": "high",
    }
    base.update(over)
    return base


def test_review_result_parses_full_payload() -> None:
    result = ReviewResult.model_validate(
        {
            "findings": [_finding()],
            "strengths": ["clear scope"],
            "disagreements_with_author": ["prefers option B"],
            "verdict": "approved_with_comments",
        }
    )
    assert result.findings[0].severity == "warning"
    assert result.verdict == "approved_with_comments"


def test_review_result_empty_findings_ok() -> None:
    result = ReviewResult.model_validate(
        {
            "findings": [],
            "strengths": [],
            "disagreements_with_author": [],
            "verdict": "approved",
        }
    )
    assert result.findings == []


@pytest.mark.parametrize("bad", ["blocker", "nit", "", "Critical"])
def test_finding_rejects_unknown_severity(bad: str) -> None:
    with pytest.raises(ValidationError):
        Finding.model_validate(_finding(severity=bad))


@pytest.mark.parametrize("bad", ["approve", "reject", ""])
def test_review_result_rejects_unknown_verdict(bad: str) -> None:
    with pytest.raises(ValidationError):
        ReviewResult.model_validate(
            {
                "findings": [],
                "strengths": [],
                "disagreements_with_author": [],
                "verdict": bad,
            }
        )


def test_review_input_is_frozen() -> None:
    inp = ReviewInput(document="d", diff="f", rules="r", self_review="s")
    assert inp.document == "d"
    with pytest.raises(dataclasses.FrozenInstanceError):
        inp.document = "z"  # type: ignore[misc]


def test_exception_hierarchy() -> None:
    assert issubclass(GeminiReviewError, InfraError)
    assert issubclass(GeminiSchemaError, GeminiReviewError)
