"""Compute per-response USD from Gemini usage_metadata (vision cost tracking)."""

from __future__ import annotations

from dataclasses import dataclass

import structlog

from libs.llm.gemini.config import PRICING

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class CostBreakdown:
    prompt_tok: int
    candidates_tok: int
    thoughts_tok: int
    cached_tok: int
    cost_usd: float


def _count(value: int | None) -> int:
    return value or 0


def usage_to_cost(usage: object, model: str) -> CostBreakdown:
    """cost = (prompt-cached)*in + cached*cache + (candidates+thoughts)*out,
    per 1M tokens. `prompt_token_count` includes the cached slice, so cached is
    subtracted from billable input to avoid double-charging (Clarify #3)."""
    prompt = _count(getattr(usage, "prompt_token_count", None))
    candidates = _count(getattr(usage, "candidates_token_count", None))
    thoughts = _count(getattr(usage, "thoughts_token_count", None))
    cached = _count(getattr(usage, "cached_content_token_count", None))
    rates = PRICING.get(model)
    if rates is None:
        # An unknown/renamed model must NOT crash after a successful, billable
        # call. Degrade to $0.00, still recording the real token counts, and
        # surface the pricing gap so PRICING gets a row added.
        logger.warning("gemini_pricing_missing", model=model, known=sorted(PRICING))
        rate_in = rate_out = rate_cache = 0.0
    else:
        rate_in, rate_out, rate_cache = rates.input, rates.output, rates.cached
    billable_input = max(prompt - cached, 0)
    cost = (
        billable_input * rate_in
        + cached * rate_cache
        + (candidates + thoughts) * rate_out
    ) / 1_000_000
    return CostBreakdown(
        prompt_tok=prompt,
        candidates_tok=candidates,
        thoughts_tok=thoughts,
        cached_tok=cached,
        cost_usd=cost,
    )
