"""Typed findings + input + errors for the Gemini cross-vendor reviewer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from libs.core.errors import InfraError

type Severity = Literal["critical", "warning", "suggestion"]
type Confidence = Literal["high", "medium", "low", "unknown"]
type Verdict = Literal["approved", "approved_with_comments", "significant_concerns"]


class Finding(BaseModel):
    """One reviewer observation. `evidence_quote` is mandatory — a finding
    without a verbatim quote is unverifiable (design §4.2 discipline)."""

    severity: Severity
    perspective: str
    location: str
    claim: str
    evidence_quote: str
    proposed_fix: str
    confidence: Confidence


class ReviewResult(BaseModel):
    """The reviewer's full structured response (Gemini `response_schema`)."""

    findings: list[Finding]
    strengths: list[str]
    disagreements_with_author: list[str]
    verdict: Verdict


@dataclass(frozen=True, slots=True)
class ReviewInput:
    """The 4 variable inputs the MCP tool assembles from its str args. NOT a
    response schema — it never leaves the Python side as a model."""

    document: str
    diff: str
    rules: str
    self_review: str


class GeminiReviewError(InfraError):
    """Unrecoverable Gemini review failure (client build / API / exhausted
    retries). The caller surfaces it as 'review skipped'."""


class GeminiSchemaError(GeminiReviewError):
    """The response could not be parsed into `ReviewResult` — retryable."""


class GeminiTruncatedError(GeminiReviewError):
    """The response hit `max_output_tokens` (finish_reason=MAX_TOKENS) —
    deliberately NOT a `GeminiSchemaError` so the retry decorator does NOT
    re-send: truncation is a budget problem, an identical retry bills a second
    identical truncation (proven 2026-07-04, 3× at 16384)."""
