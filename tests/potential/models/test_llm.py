"""NormalizedResult + NormalizedPair invariants."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from potential.models.llm import NormalizedPair, NormalizedResult


class TestNormalizedPair:
    def test_parses_valid_json(self) -> None:
        pair = NormalizedPair.model_validate_json('{"ru": "anti", "uz": "bir"}')
        assert pair.ru == "anti"
        assert pair.uz == "bir"

    def test_rejects_missing_field(self) -> None:
        with pytest.raises(ValidationError):
            NormalizedPair.model_validate_json('{"ru": "anti"}')

    def test_rejects_non_string(self) -> None:
        with pytest.raises(ValidationError):
            NormalizedPair.model_validate_json('{"ru": 5, "uz": "bir"}')

    def test_preserved_frozen(self) -> None:
        # NOTE: no extra="forbid" -- Gemini API rejects
        # additionalProperties: false. Frozen still enforced.
        pair = NormalizedPair(ru="a", uz="b")
        with pytest.raises(ValidationError):
            pair.ru = "c"  # type: ignore[misc]


class TestNormalizedResult:
    def test_success_case(self) -> None:
        r = NormalizedResult(
            reason_ru="плохо",
            reason_uz="yomon",
            original_lang="ru",
            normalized_by_llm=True,
        )
        assert r.llm_failed is False
        assert r.normalized_by_llm is True

    def test_degraded_case_both_fields_equal(self) -> None:
        r = NormalizedResult(
            reason_ru="bepushtlik",
            reason_uz="bepushtlik",
            original_lang="uz",
            normalized_by_llm=False,
            llm_failed=True,
        )
        assert r.reason_ru == r.reason_uz
        assert r.llm_failed is True

    def test_is_frozen(self) -> None:
        r = NormalizedResult(
            reason_ru="a",
            reason_uz="b",
            original_lang="ru",
            normalized_by_llm=True,
        )
        with pytest.raises((AttributeError, TypeError)):
            r.reason_ru = "c"  # type: ignore[misc]
