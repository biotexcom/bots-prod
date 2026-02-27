"""Tests for ManagerRole enum."""

import pytest

from call_bot.models.enums import ManagerRole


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
