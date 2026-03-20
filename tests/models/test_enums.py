"""Tests for StrEnum models."""

import pytest

from call_bot.models.enums import BloodType, CallResult, CesareanCount, City
from libs.models.enums import ManagerRole


class TestManagerRole:
    def test_values(self) -> None:
        assert ManagerRole.OWNER.value == "owner"
        assert ManagerRole.MANAGER.value == "manager"
        assert ManagerRole.TRAINEE.value == "trainee"
        assert ManagerRole.ACCOUNTANT.value == "accountant"

    def test_is_str(self) -> None:
        assert isinstance(ManagerRole.OWNER, str)

    def test_from_string(self) -> None:
        assert ManagerRole("manager") is ManagerRole.MANAGER

    def test_invalid_raises(self) -> None:
        with pytest.raises(ValueError, match="invalid"):
            ManagerRole("invalid")

    def test_has_exactly_four_members(self) -> None:
        assert len(ManagerRole) == 4


class TestCallResult:
    def test_values(self) -> None:
        assert CallResult.ANSWER.value == "ANSWER"
        assert CallResult.NOANSWER.value == "NOANSWER"
        assert CallResult.BUSY.value == "BUSY"
        assert CallResult.FAIL.value == "FAIL"

    def test_is_str(self) -> None:
        assert isinstance(CallResult.ANSWER, str)

    def test_from_string(self) -> None:
        assert CallResult("ANSWER") is CallResult.ANSWER

    def test_invalid_raises(self) -> None:
        with pytest.raises(ValueError, match="invalid"):
            CallResult("invalid")

    def test_has_exactly_four_members(self) -> None:
        assert len(CallResult) == 4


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
