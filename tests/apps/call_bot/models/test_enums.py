"""Tests for call_bot StrEnum models."""

import pytest

from apps.call_bot.models.enums import (
    BloodType,
    CallResult,
    City,
    ContactStatus,
    SipCause,
)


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

    def test_has_exactly_seven_members(self) -> None:
        assert len(CallResult) == 7

    def test_busyout_value(self) -> None:
        assert CallResult.BUSYOUT == "BUSYOUT"


class TestSipCause:
    def test_has_13_members(self) -> None:
        assert len(SipCause) == 13

    def test_number_not_exists(self) -> None:
        assert SipCause.NUMBER_NOT_EXISTS.value == 1

    def test_normal_clearing(self) -> None:
        assert SipCause.NORMAL_CLEARING.value == 16

    def test_user_busy(self) -> None:
        assert SipCause.USER_BUSY.value == 17

    def test_temporary_failure(self) -> None:
        assert SipCause.TEMPORARY_FAILURE.value == 41

    def test_construct_from_int(self) -> None:
        assert SipCause(16) is SipCause.NORMAL_CLEARING

    def test_unknown_code_raises(self) -> None:
        with pytest.raises(ValueError):
            SipCause(999)

    def test_is_int(self) -> None:
        assert isinstance(SipCause.NORMAL_CLEARING, int)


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
            "Не знаю",
        }

    def test_membership(self) -> None:
        assert "I+" in set(BloodType)
        assert "V+" not in set(BloodType)


class TestCity:
    def test_count(self) -> None:
        assert len(City) == 14

    def test_tashkent(self) -> None:
        assert City.TASHKENT.value == "Ташкент"

    def test_karakalpakstan(self) -> None:
        assert City.KARAKALPAKSTAN.value == "Каракалпакстан"


class TestContactStatus:
    def test_values(self) -> None:
        assert ContactStatus.NEW.value == "new"
        assert ContactStatus.ASSIGNED.value == "assigned"
        assert ContactStatus.CALLED.value == "called"
        assert ContactStatus.WARM.value == "warm"
        assert ContactStatus.HOT.value == "hot"
        assert ContactStatus.ARCHIVED.value == "archived"
        assert ContactStatus.BLOCKED.value == "blocked"
        assert ContactStatus.IN_PROGRAM.value == "in_program"
        assert len(ContactStatus) == 8

    def test_is_str(self) -> None:
        assert isinstance(ContactStatus.NEW, str)

    def test_from_string(self) -> None:
        assert ContactStatus("assigned") is ContactStatus.ASSIGNED

    def test_invalid_raises(self) -> None:
        with pytest.raises(ValueError, match="invalid"):
            ContactStatus("invalid")
