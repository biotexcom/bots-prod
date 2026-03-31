"""Tests for visa_bot domain enums."""

import pytest

from visa_bot.models.enums import (
    Country,
    ExtensionType,
    FinishReason,
    GirlStatus,
    ProgramStatus,
    StaySource,
)


class TestCountry:
    def test_values_match_db_check(self) -> None:
        """Enum values must match DB CHECK (country IN ('ua', 'md', 'uz'))."""
        assert {str(c) for c in Country} == {"ua", "md", "uz"}

    def test_string_representation(self) -> None:
        assert str(Country.UA) == "ua"
        assert str(Country.MD) == "md"
        assert str(Country.UZ) == "uz"


class TestGirlStatus:
    def test_values_match_db_check(self) -> None:
        """DB CHECK (status IN ('active', 'archived', 'paused'))."""
        assert {str(s) for s in GirlStatus} == {"active", "archived", "paused"}


class TestFinishReason:
    def test_values_match_db_check(self) -> None:
        """DB CHECK (finish_reason IN ('completed', 'blacklisted', 'paused'))."""
        assert {str(r) for r in FinishReason} == {"completed", "blacklisted", "paused"}


class TestExtensionType:
    def test_values_match_db_check(self) -> None:
        """DB CHECK (type IN ('dms_extension', 'deportation', 'residence_permit'))."""
        assert {str(t) for t in ExtensionType} == {
            "dms_extension",
            "deportation",
            "residence_permit",
        }


class TestStaySource:
    def test_values_match_db_check(self) -> None:
        """DB CHECK (source IN ('photo', 'manual'))."""
        assert {str(s) for s in StaySource} == {"photo", "manual"}


class TestProgramStatus:
    def test_values_match_db_check(self) -> None:
        """DB CHECK (status IN ('active', 'born', 'miscarriage'))."""
        assert {str(s) for s in ProgramStatus} == {"active", "born", "miscarriage"}


class TestAllEnumsAreStrEnum:
    @pytest.mark.parametrize(
        "enum_cls",
        [
            Country,
            GirlStatus,
            FinishReason,
            ExtensionType,
            StaySource,
            ProgramStatus,
        ],
    )
    def test_is_str_subclass(self, enum_cls: type) -> None:
        """All enums are StrEnum — values usable as plain strings."""
        for member in enum_cls:
            assert isinstance(member, str)
