"""Phase S14 §7.6 — BMI formatter for main-card header.

Pure presentation helper. Accepts height in cm, weight in kg, returns a
formatted line:

    📏 {height}/{weight} (ИМТ {bmi})            ← BMI in normal range 18.5-24.9
    📏 {height}/{weight} (ИМТ {bmi:.1f} +{n} кг) ← underweight (kg to gain)
    📏 {height}/{weight} (ИМТ {bmi:.1f} -{n} кг) ← overweight (kg to lose)

Empty string if either height or weight is None. Bilingual «кг» / «kg».
"""

from __future__ import annotations

from typing import Final

from libs.i18n import _t

_NORMAL_MIN: Final[float] = 18.5
_NORMAL_MAX: Final[float] = 24.9


def format_bmi(height_cm: int | None, weight_kg: int | None) -> str:
    """Return main-card-header BMI line, or "" when inputs are missing."""
    if not height_cm or not weight_kg:
        return ""
    height_m = height_cm / 100
    bmi = weight_kg / (height_m * height_m)
    kg_label = _t(ru="кг", uz="kg")
    if bmi < _NORMAL_MIN:
        target = _NORMAL_MIN * height_m * height_m
        delta = round(target - weight_kg)
        return f"📏 {height_cm}/{weight_kg} (ИМТ {bmi:.1f} +{delta} {kg_label})"
    if bmi > _NORMAL_MAX:
        target = _NORMAL_MAX * height_m * height_m
        delta = round(weight_kg - target)
        return f"📏 {height_cm}/{weight_kg} (ИМТ {bmi:.1f} -{delta} {kg_label})"
    return f"📏 {height_cm}/{weight_kg} (ИМТ {bmi:.0f})"
