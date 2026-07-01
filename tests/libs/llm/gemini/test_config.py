from __future__ import annotations

import dataclasses

import pytest

from libs.llm.gemini.config import PRICING, GeminiConfig


def test_default_config_tuned_for_review() -> None:
    cfg = GeminiConfig()
    assert cfg.thinking_level == "high"
    assert cfg.temperature == 0.1
    assert cfg.candidate_count == 1
    assert cfg.max_output_tokens == 16384
    assert cfg.safety_off is True
    assert isinstance(cfg.seed, int)


def test_config_is_frozen() -> None:
    cfg = GeminiConfig()
    with pytest.raises(dataclasses.FrozenInstanceError):
        cfg.temperature = 0.9  # type: ignore[misc]


def test_pricing_has_review_and_flash_models() -> None:
    assert PRICING["gemini-3.1-pro-preview"] == (1.25, 10.00, 0.13)
    assert PRICING["gemini-3.5-flash"] == (0.30, 2.50, 0.03)
    # every row is (in, out, cache), all positive
    for row in PRICING.values():
        assert len(row) == 3 and all(r > 0 for r in row)
