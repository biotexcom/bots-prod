"""S32 — BMI formatter. Thresholds: 18/33. Icons: ❗⬆️/❗⬇️."""

from __future__ import annotations

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.bmi import format_bmi


def test_normal_bmi_no_delta() -> None:
    _lang_var.set("ru")
    assert format_bmi(height_cm=165, weight_kg=60) == "📏 165/60 (ИМТ 22)"


def test_underweight_shows_gain_icon() -> None:
    _lang_var.set("ru")
    # 165cm, 45kg → BMI 16.5; target at 18 → ~49kg → delta 4
    assert format_bmi(height_cm=165, weight_kg=45) == "📏 165/45 (ИМТ 16.5 ❗⬆️4кг)"


def test_overweight_shows_lose_icon() -> None:
    _lang_var.set("ru")
    # 165cm, 100kg → BMI 36.7; target at 33 → ~90kg → delta 10
    assert format_bmi(height_cm=165, weight_kg=100) == "📏 165/100 (ИМТ 36.7 ❗⬇️10кг)"


def test_uz_branch_uses_kg() -> None:
    _lang_var.set("uz")
    out = format_bmi(height_cm=165, weight_kg=45)
    assert "kg" in out
    assert out.startswith("📏 165/45")


def test_height_or_weight_none_returns_empty_string() -> None:
    _lang_var.set("ru")
    assert format_bmi(None, 60) == ""
    assert format_bmi(165, None) == ""
    assert format_bmi(None, None) == ""


def test_bmi_in_normal_range_no_icon() -> None:
    _lang_var.set("ru")
    # 170cm @ 54kg → BMI 18.7 (within 18-33)
    out = format_bmi(170, 54)
    assert "❗" not in out


def test_upper_boundary_33_no_icon() -> None:
    _lang_var.set("ru")
    # 170cm @ 71kg → BMI 24.57 (within 18-33)
    out = format_bmi(170, 71)
    assert "❗" not in out
