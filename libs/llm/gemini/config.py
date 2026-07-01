"""Gemini reviewer knobs (primitives only — translated to the SDK config in
review.py so this module stays import-free of google.genai) + the pricing
table used by cost.py."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal, NamedTuple


class PriceRow(NamedTuple):
    """USD per 1M tokens. Named fields (not a bare 3-tuple) so adding a model
    can't silently transpose output/cached. `output` includes thinking tokens
    (Vertex bills thoughts as output)."""

    input: float
    output: float
    cached: float


# Prices as of 2026-06-30 — re-check against the Vertex pricing page whenever
# the model is bumped (design §4.1).
PRICING: Final[dict[str, PriceRow]] = {
    "gemini-3.1-pro-preview": PriceRow(input=1.25, output=10.00, cached=0.13),  # ≤200k
    "gemini-3.5-flash": PriceRow(input=0.30, output=2.50, cached=0.03),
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
