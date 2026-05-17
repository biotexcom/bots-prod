"""S32: BMI thresholds 18/33, icons ❗⬆️/❗⬇️."""

from potential.features.potential_pipeline.render.bmi import format_bmi


def test_bmi_normal_range_18_to_33():
    result = format_bmi(165, 58)  # BMI ~21.3
    assert "ИМТ 21" in result
    assert "❗" not in result


def test_bmi_overweight_above_33():
    result = format_bmi(165, 100)  # BMI ~36.7
    assert "❗⬇️" in result


def test_bmi_underweight_below_18():
    result = format_bmi(165, 47)  # BMI ~17.3
    assert "❗⬆️" in result


def test_bmi_just_above_18_is_normal():
    result = format_bmi(165, 50)  # BMI ~18.4
    assert "❗" not in result


def test_bmi_overweight_delta():
    # 165cm, 100kg → BMI 36.7, target = 33*1.65^2 = 89.8 → 90, delta = 10
    result = format_bmi(165, 100)
    assert "10" in result


def test_bmi_underweight_delta():
    # 165cm, 47kg → BMI 17.3, target = 18*1.65^2 = 49.0 → 49, delta = 2
    result = format_bmi(165, 47)
    assert "2" in result


def test_bmi_none_inputs():
    assert format_bmi(None, 58) == ""
    assert format_bmi(165, None) == ""
    assert format_bmi(None, None) == ""
