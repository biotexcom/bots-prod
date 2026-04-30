"""NormalizedResult + NormalizedPair invariants (Phase S12 — 4-field schema)."""

from __future__ import annotations

import warnings

import pytest
from pydantic import BaseModel, ValidationError

from potential.models.llm import NormalizedPair, NormalizedResult


class TestNormalizedPair:
    """Legacy Gemini schema — kept until S13 cleanup."""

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
        pair = NormalizedPair(ru="a", uz="b")
        with pytest.raises(ValidationError):
            pair.ru = "c"  # type: ignore[misc]


class TestNormalizedResult:
    def test_has_4_fields_plus_metadata(self) -> None:
        keys = NormalizedResult.model_fields.keys()
        assert {"short_ru", "short_uz", "full_ru", "full_uz"}.issubset(keys)
        assert {"original_lang", "normalized_by_llm", "llm_failed"}.issubset(keys)

    def test_is_pydantic_basemodel_subclass(self) -> None:
        assert issubclass(NormalizedResult, BaseModel)

    def test_model_config_frozen(self) -> None:
        # `model_config["frozen"]` is the canonical pydantic-2 frozen flag.
        assert NormalizedResult.model_config.get("frozen") is True

    def test_success_case(self) -> None:
        r = NormalizedResult(
            short_ru="плохо",
            short_uz="yomon",
            full_ru="плохо себя чувствует",
            full_uz="o'zini yomon his qilmoqda",
            original_lang="ru",
            normalized_by_llm=True,
        )
        assert r.llm_failed is False
        assert r.normalized_by_llm is True

    def test_degraded_case_short_equals_full(self) -> None:
        r = NormalizedResult(
            short_ru="bepushtlik",
            short_uz="bepushtlik",
            full_ru="bepushtlik",
            full_uz="bepushtlik",
            original_lang="uz",
            normalized_by_llm=False,
            llm_failed=True,
        )
        assert r.short_ru == r.short_uz
        assert r.llm_failed is True

    def test_is_frozen(self) -> None:
        r = NormalizedResult(
            short_ru="a",
            short_uz="b",
            full_ru="a",
            full_uz="b",
            original_lang="ru",
            normalized_by_llm=True,
        )
        with pytest.raises((AttributeError, TypeError, ValidationError)):
            r.short_ru = "c"  # type: ignore[misc]

    def test_reason_ru_property_emits_deprecation_warning(self) -> None:
        r = NormalizedResult(
            short_ru="a",
            short_uz="b",
            full_ru="aa",
            full_uz="bb",
            original_lang="ru",
            normalized_by_llm=True,
        )
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always")
            value = r.reason_ru
        assert value == "a"
        assert any(issubclass(w.category, DeprecationWarning) for w in captured)

    def test_reason_uz_property_returns_short_uz(self) -> None:
        r = NormalizedResult(
            short_ru="a",
            short_uz="b",
            full_ru="aa",
            full_uz="bb",
            original_lang="ru",
            normalized_by_llm=True,
        )
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            assert r.reason_uz == "b"
