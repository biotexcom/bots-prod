"""Phase S14 §7.6 — BMI formatter for main-card header.

Pure function: given height (cm) and weight (kg), returns a localized line:

    📏 165/60 (ИМТ 22)               ← normal range
    📏 165/45 (ИМТ 16.5 +5 кг)       ← underweight: how many kg to gain
    📏 165/80 (ИМТ 29.4 -12 кг)      ← overweight: how many kg to lose

Empty string when height or weight is missing. Bilingual: «кг» / «kg».
"""

from __future__ import annotations

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.bmi import format_bmi


def test_normal_bmi_no_delta() -> None:
    _lang_var.set("ru")
    # 165cm, 60kg → BMI 22.04 → rounds to 22 (no delta line).
    assert format_bmi(height_cm=165, weight_kg=60) == "📏 165/60 (ИМТ 22)"


def test_underweight_shows_plus_delta_kg() -> None:
    _lang_var.set("ru")
    # 165cm, 45kg → BMI 16.5; target weight at BMI 18.5 is ≈50.4 → +5 кг.
    assert format_bmi(height_cm=165, weight_kg=45) == "📏 165/45 (ИМТ 16.5 +5 кг)"


def test_overweight_shows_minus_delta_kg() -> None:
    _lang_var.set("ru")
    # 165cm, 80kg → BMI 29.4; target at BMI 24.9 is ≈67.8 → -12 кг.
    assert format_bmi(height_cm=165, weight_kg=80) == "📏 165/80 (ИМТ 29.4 -12 кг)"


def test_uz_branch_uses_kg() -> None:
    _lang_var.set("uz")
    out = format_bmi(height_cm=165, weight_kg=45)
    # Uzbek branch keeps the weight-kg suffix in Latin; the literal string
    # convention is still "кг" → "kg" in UZ.
    assert "kg" in out
    assert out.startswith("📏 165/45")


def test_height_or_weight_none_returns_empty_string() -> None:
    _lang_var.set("ru")
    assert format_bmi(None, 60) == ""
    assert format_bmi(165, None) == ""
    assert format_bmi(None, None) == ""


def test_lower_bmi_boundary_18_5_no_delta() -> None:
    _lang_var.set("ru")
    # Choose weight that makes BMI exactly 18.5 → no delta. 170cm at 18.5 = 53.465 → 53kg ≈ 18.34 (under) — so step-back.
    # Use 170cm @ 54kg → BMI 18.69 → "ИМТ 18.7" (within normal).
    out = format_bmi(170, 54)
    assert "ИМТ 18.7" in out or "ИМТ 19" in out  # within normal — no delta
    assert "+" not in out and "-" not in out


def test_upper_bmi_boundary_24_9_no_delta() -> None:
    _lang_var.set("ru")
    # 170cm @ 71kg → BMI ≈24.57 (within normal)
    out = format_bmi(170, 71)
    assert "+" not in out and "-" not in out
