"""Tests for call_report row builder."""

from libs.google_sheets.call_report import (
    build_potential_row,
    build_row,
    headers,
    potential_headers,
    potential_sheet_title,
    results_sheet_title,
    spreadsheet_title,
)
from libs.i18n import _lang_var


class TestHeaders:
    def test_returns_15_columns(self) -> None:
        assert len(headers()) == 15

    def test_first_column_is_date(self) -> None:
        h = headers()
        assert h[0] in ("Дата", "Sana")

    def test_last_column_is_unitalk_text(self) -> None:
        h = headers()
        assert h[14] in ("Unitalk текст", "Unitalk matn")


class TestSpreadsheetTitle:
    def test_ru_title(self) -> None:
        title = spreadsheet_title("Анна")
        assert "Анна" in title

    def test_contains_prefix(self) -> None:
        title = spreadsheet_title("Test")
        assert "Звонки" in title or "Qo'ng'iroqlar" in title


class TestBuildRow:
    def test_returns_15_elements(self) -> None:
        row = build_row(
            phone="+998901234567",
            name="Anna",
            city="Tashkent",
            age=28,
            height=168,
            weight=55,
            children_count=1,
            cesarean_count="0",
            blood_type="II+",
            disposition_text="🔔 Гудки",
            seconds_talk=0,
            unitalk_code="NOANSWER:16",
            unitalk_text="📵 Не берёт",
        )
        assert len(row) == 15

    def test_phone_in_row(self) -> None:
        row = build_row(
            phone="+998901234567",
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
            disposition_text="🔔 Гудки",
            seconds_talk=0,
            unitalk_code="NOANSWER:16",
            unitalk_text="📵 Не берёт",
        )
        assert row[2] == "+998901234567"

    def test_none_fields_become_empty_string(self) -> None:
        row = build_row(
            phone="+998901234567",
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
            disposition_text="🔔 Гудки",
            seconds_talk=0,
            unitalk_code="NOANSWER:16",
            unitalk_text="📵 Не берёт",
        )
        assert row[3] == ""  # name
        assert row[4] == ""  # city
        assert row[5] == ""  # age
        assert row[9] == ""  # cesarean_count
        assert row[10] == ""  # blood_type

    def test_zero_age_preserved(self) -> None:
        """age=0 should be '0', not empty string (truthiness bug check)."""
        row = build_row(
            phone="+998901234567",
            name=None,
            city=None,
            age=0,
            height=0,
            weight=0,
            children_count=0,
            cesarean_count=None,
            blood_type=None,
            disposition_text="🔔 Гудки",
            seconds_talk=0,
            unitalk_code="NOANSWER:16",
            unitalk_text="📵 Не берёт",
        )
        assert row[5] == "0"  # age
        assert row[6] == "0"  # height
        assert row[7] == "0"  # weight
        assert row[8] == "0"  # children_count

    def test_disposition_text_preserved(self) -> None:
        row = build_row(
            phone="+998901234567",
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
            disposition_text="🟢 Хочет в программу",
            seconds_talk=45,
            unitalk_code="ANSWER:16",
            unitalk_text="✅ Ответил",
        )
        assert row[11] == "🟢 Хочет в программу"
        assert row[12] == "45"
        assert row[13] == "ANSWER:16"
        assert row[14] == "✅ Ответил"

    def test_date_and_time_format(self) -> None:
        row = build_row(
            phone="+998901234567",
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
            disposition_text="test",
            seconds_talk=0,
            unitalk_code="NOANSWER:16",
            unitalk_text="test",
        )
        # Date: DD.MM.YYYY
        assert len(row[0]) == 10
        assert row[0][2] == "."
        assert row[0][5] == "."
        # Time: HH:MM
        assert len(row[1]) == 5
        assert row[1][2] == ":"


class TestSheetTitleFunctions:
    def test_results_sheet_title_russian(self) -> None:
        _lang_var.set("ru")
        assert results_sheet_title() == "Результаты"

    def test_results_sheet_title_uzbek(self) -> None:
        _lang_var.set("uz")
        assert results_sheet_title() == "Natijalar"

    def test_potential_sheet_title_russian(self) -> None:
        _lang_var.set("ru")
        assert potential_sheet_title() == "Потенциальные"

    def test_potential_sheet_title_uzbek(self) -> None:
        _lang_var.set("uz")
        assert potential_sheet_title() == "Potentsial"


class TestPotentialHeaders:
    def test_returns_12_columns(self) -> None:
        assert len(potential_headers()) == 12

    def test_first_column_is_date(self) -> None:
        h = potential_headers()
        assert h[0] in ("Дата", "Sana")

    def test_last_column_is_disposition(self) -> None:
        h = potential_headers()
        assert h[11] in ("Решение", "Qaror")

    def test_no_unitalk_columns(self) -> None:
        h = potential_headers()
        assert len(h) == 12
        for col in h:
            assert "Unitalk" not in col
            assert "Длительность" not in col
            assert "Davomiylik" not in col


class TestBuildPotentialRow:
    def test_returns_12_elements(self) -> None:
        row = build_potential_row(
            phone="+998901234567",
            name="Anna",
            city="Tashkent",
            age=28,
            height=168,
            weight=55,
            children_count=1,
            cesarean_count="0",
            blood_type="II+",
            disposition_text="🟢 Хочет в программу",
        )
        assert len(row) == 12

    def test_phone_in_row(self) -> None:
        row = build_potential_row(
            phone="+998901234567",
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
            disposition_text="🟢 Хочет в программу",
        )
        assert row[2] == "+998901234567"

    def test_disposition_is_last(self) -> None:
        row = build_potential_row(
            phone="+998901234567",
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
            disposition_text="🟢 Хочет в программу",
        )
        assert row[11] == "🟢 Хочет в программу"

    def test_none_fields_become_empty(self) -> None:
        row = build_potential_row(
            phone="+998901234567",
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
            disposition_text="test",
        )
        assert row[3] == ""  # name
        assert row[4] == ""  # city
        assert row[10] == ""  # blood_type

    def test_date_and_time_format(self) -> None:
        row = build_potential_row(
            phone="+998901234567",
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
            disposition_text="test",
        )
        # Date: DD.MM.YYYY
        assert len(row[0]) == 10
        assert row[0][2] == "."
        assert row[0][5] == "."
        # Time: HH:MM
        assert len(row[1]) == 5
        assert row[1][2] == ":"
