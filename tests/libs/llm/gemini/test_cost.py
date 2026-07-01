from __future__ import annotations

import csv
from pathlib import Path
from types import SimpleNamespace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from libs.llm.gemini.cost import (
    LedgerRow,
    append_ledger_row,
    usage_to_cost,
)


def _usage(prompt: int, cand: int, thoughts: int, cached: int) -> SimpleNamespace:
    return SimpleNamespace(
        prompt_token_count=prompt,
        candidates_token_count=cand,
        thoughts_token_count=thoughts,
        cached_content_token_count=cached,
    )


def test_cost_no_cache_matches_design_formula() -> None:
    # 1M prompt, 100k candidates, 50k thoughts, 0 cached on the pro model:
    # in=2.00, out=12.00 → 2.00 + (0.15)*12 = 2.00 + 1.8 = 3.80
    bd = usage_to_cost(_usage(1_000_000, 100_000, 50_000, 0), "gemini-3.1-pro-preview")
    assert bd.cost_usd == pytest.approx(3.80)
    assert bd.thoughts_tok == 50_000


def test_cost_subtracts_cached_from_billable_input() -> None:
    # 1M prompt of which 1M cached → billable input 0; cached billed at 0.20.
    bd = usage_to_cost(_usage(1_000_000, 0, 0, 1_000_000), "gemini-3.1-pro-preview")
    assert bd.cost_usd == pytest.approx(0.20)


def test_unknown_model_degrades_to_zero_cost_keeping_tokens() -> None:
    # An unlisted/renamed model must NOT raise (that would discard a paid
    # review after a successful call) — cost degrades to 0.0 while the real
    # token counts are still recorded.
    bd = usage_to_cost(_usage(1_000, 200, 50, 0), "gemini-99-unlisted")
    assert bd.cost_usd == 0.0
    assert bd.prompt_tok == 1_000
    assert bd.candidates_tok == 200
    assert bd.thoughts_tok == 50


def test_none_token_counts_treated_as_zero() -> None:
    bd = usage_to_cost(
        SimpleNamespace(
            prompt_token_count=None,
            candidates_token_count=None,
            thoughts_token_count=None,
            cached_content_token_count=None,
        ),
        "gemini-3.5-flash",
    )
    assert bd.cost_usd == 0.0


@settings(max_examples=100, deadline=None)
@given(
    prompt=st.integers(min_value=0, max_value=5_000_000),
    cand=st.integers(min_value=0, max_value=5_000_000),
    thoughts=st.integers(min_value=0, max_value=5_000_000),
    cached=st.integers(min_value=0, max_value=5_000_000),
)
def test_cost_never_negative_for_any_nonnegative_usage(
    prompt: int, cand: int, thoughts: int, cached: int
) -> None:
    # A malformed usage payload could report cached > prompt; the max(..., 0)
    # floor on billable input must keep the cost non-negative regardless.
    bd = usage_to_cost(_usage(prompt, cand, thoughts, cached), "gemini-3.1-pro-preview")
    assert bd.cost_usd >= 0.0


def test_ledger_writes_header_once_then_appends(tmp_path: Path) -> None:
    path = tmp_path / "costs.csv"
    row = LedgerRow(
        phase="p",
        stage="§6",
        model="gemini-3.1-pro-preview",
        prompt_tok=10,
        candidates_tok=2,
        thoughts_tok=1,
        cached_tok=0,
        cost_usd=0.5,
        findings_count=3,
        status="ok",
    )
    append_ledger_row(path, row)
    append_ledger_row(path, row)
    rows = list(csv.reader(path.read_text().splitlines()))
    assert rows[0] == [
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
    ]
    assert len(rows) == 3  # header + 2 data rows
    assert rows[1][1:4] == ["p", "§6", "gemini-3.1-pro-preview"]
