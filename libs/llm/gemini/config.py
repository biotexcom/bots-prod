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


# USD per 1M tokens, Standard tier, `global` endpoint — verified 2026-07-01
# against cloud.google.com/vertex-ai/generative-ai/pricing + ai.google.dev
# (both agree). pro-preview is the ≤200k tier ($4/$18 above 200k). Re-check
# against the Vertex pricing page whenever the model is bumped (design §4.1).
PRICING: Final[dict[str, PriceRow]] = {
    "gemini-3.1-pro-preview": PriceRow(input=2.00, output=12.00, cached=0.20),  # ≤200k
    "gemini-3.5-flash": PriceRow(input=1.50, output=9.00, cached=0.15),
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
    # Thinking tokens count against this too. 16384 proved TOO SMALL on a
    # plan-sized input (2026-07-04: thinking ate ~15.7k → the JSON truncated at
    # the cap on all 3 attempts, billed with zero result). 65536 = the model's
    # documented ceiling (docs.cloud.google.com …/models/gemini/3-1-pro); the
    # cap is an upper bound — only actually-generated tokens are billed.
    max_output_tokens: int = 65536
    # Internal medical text → disable safety filters (BLOCK_NONE per category).
    safety_off: bool = True
    # top_p / top_k left unset for 3.x (SDK/model defaults).
