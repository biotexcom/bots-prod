"""Compute per-response USD from usage_metadata + append the cost ledger.
Written ONCE per BILLED response (design §4.4): the success row (`status="ok"`)
AND every billed-but-unparseable 200 (`status="unparseable"`) — a 200 produces
tokens even when its JSON fails validation, so the ledger tracks that spend too.
All values are internal/controlled → the CSV-injection rule (security.md §1) is
N/A."""

from __future__ import annotations

import csv
from dataclasses import astuple, dataclass
from pathlib import Path

import structlog

from libs.core.timezone import now_tashkent
from libs.llm.gemini.config import PRICING

logger = structlog.get_logger(__name__)

_HEADER: tuple[str, ...] = (
    "timestamp",
    "phase",
    "stage",
    "model",
    "prompt_tok",
    "candidates_tok",
    "thoughts_tok",
    "cached_tok",
    "cost_usd",
    "findings_count",
    "status",
)


@dataclass(frozen=True, slots=True)
class CostBreakdown:
    prompt_tok: int
    candidates_tok: int
    thoughts_tok: int
    cached_tok: int
    cost_usd: float


@dataclass(frozen=True, slots=True)
class LedgerRow:
    phase: str
    stage: str
    model: str
    prompt_tok: int
    candidates_tok: int
    thoughts_tok: int
    cached_tok: int
    cost_usd: float
    findings_count: int  # count of findings raised (0 on a failed review)
    status: str  # "ok" | "unparseable"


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
        # call (that would discard the paid review result and write no ledger
        # row). Degrade to $0.00, still recording the real token counts, and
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


def append_ledger_row(path: Path, row: LedgerRow) -> None:
    """Append one row; write the header iff the file does not exist yet."""
    path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        if write_header:
            writer.writerow(_HEADER)
        writer.writerow((now_tashkent().isoformat(), *astuple(row)))
