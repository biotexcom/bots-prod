from libs.core.i18n import _lang_var
from libs.templates.anketa_block import format_anketa_block, format_bmi_line


def test_bmi_underweight_shows_gain_no_exclamation() -> None:
    line = format_bmi_line(170, 45)  # bmi ≈ 15.6 < 18, needs +7 kg to reach 18
    assert line == "📊 ИМТ: 15.6 ⬆️ +7 кг"  # exact: pins the gain-delta formula
    assert "!" not in line and "❗" not in line


def test_bmi_overweight_shows_lose() -> None:
    line = format_bmi_line(150, 90)  # bmi = 40 > 33, needs −16 kg to reach 33
    assert line == "📊 ИМТ: 40.0 ⬇️ −16 кг"  # exact: pins the loss-delta formula
    assert "!" not in line


def test_bmi_normal_has_no_suffix() -> None:
    line = format_bmi_line(170, 65)  # bmi ≈ 22.5
    assert line == "📊 ИМТ: 22.5"


def test_bmi_boundaries_18_and_33_are_normal() -> None:
    # [18, 33] is the INCLUSIVE normal range: exactly 18 or 33 carries NO suffix.
    # Guards the strict `< 18` / `> 33` comparisons against `<=` / `>=` mutations.
    assert format_bmi_line(100, 18) == "📊 ИМТ: 18.0"  # bmi == 18.0 exactly
    assert format_bmi_line(100, 33) == "📊 ИМТ: 33.0"  # bmi == 33.0 exactly


def test_bmi_missing_height_or_weight_is_empty() -> None:
    assert format_bmi_line(None, 60) == ""
    assert format_bmi_line(170, None) == ""
    assert format_bmi_line(0, 60) == ""


def test_anketa_zero_children_is_shown_none_is_omitted() -> None:
    block = format_anketa_block(
        title="📋 Анкета",
        name="Аня",
        city=None,
        age=None,
        height=None,
        weight=None,
        children_count=0,
        cesarean_count=None,
        blood_type=None,
        phones=[],
    )
    assert "👶" in block and ": 0" in block  # 0 shown
    assert "🏥" not in block  # cesarean None omitted
    assert "🎂" not in block  # age None omitted


def test_anketa_uz_branch_labels() -> None:
    _lang_var.set("uz")
    try:
        block = format_anketa_block(
            title="📋 Anketa",
            name=None,
            city=None,
            age=23,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
            phones=[],
        )
        assert "Yosh: 23" in block
    finally:
        _lang_var.set("ru")
