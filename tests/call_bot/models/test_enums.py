"""Tests for call_bot StrEnum models."""

import pytest

from call_bot.models.enums import BloodType, CallResult, CesareanCount, City


class TestCallResult:
    def test_values(self) -> None:
        assert CallResult.ANSWER.value == "ANSWER"
        assert CallResult.NOANSWER.value == "NOANSWER"
        assert CallResult.BUSY.value == "BUSY"
        assert CallResult.FAIL.value == "FAIL"
        assert CallResult.NOMONEY.value == "NOMONEY"
        assert CallResult.UNKNOWN.value == "UNKNOWN"

    def test_is_str(self) -> None:
        assert isinstance(CallResult.ANSWER, str)

    def test_from_string(self) -> None:
        assert CallResult("ANSWER") is CallResult.ANSWER

    def test_from_string_nomoney(self) -> None:
        assert CallResult("NOMONEY") is CallResult.NOMONEY

    def test_invalid_raises(self) -> None:
        with pytest.raises(ValueError, match="invalid"):
            CallResult("invalid")

    def test_has_exactly_six_members(self) -> None:
        assert len(CallResult) == 6


class TestBloodType:
    def test_all_values(self) -> None:
        values = set(BloodType)
        assert values == {
            "I+",
            "I-",
            "II+",
            "II-",
            "III+",
            "III-",
            "IV+",
            "IV-",
            "bilmayman",
        }

    def test_membership(self) -> None:
        assert "I+" in set(BloodType)
        assert "V+" not in set(BloodType)


class TestCity:
    def test_count(self) -> None:
        assert len(City) == 14

    def test_tashkent(self) -> None:
        assert City.TASHKENT.value == "Toshkent"

    def test_karakalpakstan(self) -> None:
        assert City.KARAKALPAKSTAN.value == "Qoraqalpog'iston"


class TestCesareanCount:
    def test_all_values(self) -> None:
        values = set(CesareanCount)
        assert values == {"0", "1", "2", "ko'proq"}
