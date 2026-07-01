"""Gemini reviewer knobs (primitives only — translated to the SDK config in
review.py so this module stays import-free of google.genai) + the pricing
table used by cost.py."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal

# USD per 1M tokens: (input, output, cached-input). Output includes thinking
# tokens (Vertex bills thoughts as output). Prices as of 2026-06-30 — re-check
# against the Vertex pricing page whenever the model is bumped (design §4.1).
type PriceRow = tuple[float, float, float]

PRICING: Final[dict[str, PriceRow]] = {
    "gemini-3.1-pro-preview": (1.25, 10.00, 0.13),  # ≤200k input tier
    "gemini-3.5-flash": (0.30, 2.50, 0.03),
}

# Fixed seed → reproducible re-runs so an honest re-compare is possible.
_REVIEW_SEED: Final[int] = 20260630


@dataclass(frozen=True, slots=True)
class GeminiConfig:
    """Review-tuned generation knobs. 3.1 Pro defaults to thinking 'low';
    review needs max reasoning → 'high'. Near-deterministic critique."""

    thinking_level: Literal["high", "low"] = "high"
    temperature: float = 0.1
    seed: int = _REVIEW_SEED
    candidate_count: int = 1
    # Thinking tokens count against this too → headroom.
    max_output_tokens: int = 16384
    # Internal medical text → disable safety filters (BLOCK_NONE per category).
    safety_off: bool = True
    # top_p / top_k left unset for 3.x (SDK/model defaults).
