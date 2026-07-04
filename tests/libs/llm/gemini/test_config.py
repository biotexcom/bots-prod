from __future__ import annotations

import dataclasses

import pytest

from libs.llm.gemini.config import PRICING, GeminiConfig


def test_default_config_tuned_for_review() -> None:
    cfg = GeminiConfig()
    assert cfg.thinking_level == "high"
    assert cfg.temperature == 0.1
    assert cfg.candidate_count == 1
    # 65536 = the model's documented output ceiling; 16384 proved too small on
    # plan-sized inputs (thinking counts against the cap — 2026-07-04 incident).
    assert cfg.max_output_tokens == 65536
    assert cfg.safety_off is True
    assert isinstance(cfg.seed, int)


def test_config_is_frozen() -> None:
    cfg = GeminiConfig()
    with pytest.raises(dataclasses.FrozenInstanceError):
        cfg.temperature = 0.9  # type: ignore[misc]


def test_pricing_has_review_and_flash_models() -> None:
    # Standard tier, `global` endpoint — verified 2026-07-01 against the
    # official Vertex + Gemini API pricing pages.
    assert PRICING["gemini-3.1-pro-preview"] == (2.00, 12.00, 0.20)
    assert PRICING["gemini-3.5-flash"] == (1.50, 9.00, 0.15)
    # every row is (input, output, cached), all positive
    for row in PRICING.values():
        assert (row.input, row.output, row.cached) == tuple(row)
        assert all(r > 0 for r in row)
