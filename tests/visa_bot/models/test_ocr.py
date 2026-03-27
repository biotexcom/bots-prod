import pytest

from visa_bot.models.ocr import PassportOcrResult


class TestPassportOcrResult:
    def test_full_name_all_parts(self) -> None:
        r = PassportOcrResult(
            last_name="Мирзакаримова",
            first_name="Дильноза",
            middle_name="Азадбековна",
        )
        assert r.full_name() == "Мирзакаримова Дильноза Азадбековна"

    def test_full_name_no_middle(self) -> None:
        r = PassportOcrResult(last_name="Kim", first_name="Anna")
        assert r.full_name() == "Kim Anna"

    def test_full_name_empty(self) -> None:
        r = PassportOcrResult()
        assert r.full_name() == ""

    def test_has_required_fields_all_present(self) -> None:
        r = PassportOcrResult(
            last_name="Test",
            first_name="User",
            date_of_birth="01.01.1990",
            passport_number="FA123456",
            valid_until="01.01.2030",
        )
        assert r.has_required_fields()

    def test_has_required_fields_missing_name(self) -> None:
        r = PassportOcrResult(
            date_of_birth="01.01.1990",
            passport_number="FA123456",
            valid_until="01.01.2030",
        )
        assert not r.has_required_fields()

    def test_has_required_fields_missing_passport(self) -> None:
        r = PassportOcrResult(last_name="A", first_name="B")
        assert not r.has_required_fields()

    def test_frozen(self) -> None:
        r = PassportOcrResult(last_name="A")
        with pytest.raises(Exception):  # noqa: B017
            r.last_name = "B"  # type: ignore[misc]

    def test_from_json(self) -> None:
        raw = '{"last_name": "Kim", "first_name": "Anna", "passport_number": "FA123"}'
        r = PassportOcrResult.model_validate_json(raw)
        assert r.last_name == "Kim"
        assert r.passport_number == "FA123"
        assert r.error is None
