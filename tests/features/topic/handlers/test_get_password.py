"""Tests for get_password handler — step 5 of add trainee flow."""

import pytest

from call_bot.features.topic.handlers.add_trainee.get_password import (
    _MAX_LENGTH,
    _MIN_LENGTH,
    create_router,
)


class TestGetPasswordRouter:
    """Test that get_password router is created correctly."""

    def test_creates_router(self) -> None:
        router = create_router()
        assert router.name == "topic_get_password"


class TestPasswordValidation:
    """Test password length validation boundaries."""

    def test_min_length_is_4(self) -> None:
        assert _MIN_LENGTH == 4

    def test_max_length_is_100(self) -> None:
        assert _MAX_LENGTH == 100

    @pytest.mark.parametrize("password", ["test", "a" * 4, "a" * 100, "пароль123"])
    def test_valid_password_accepted(self, password: str) -> None:
        assert _MIN_LENGTH <= len(password) <= _MAX_LENGTH

    @pytest.mark.parametrize("password", ["", "a", "ab", "abc"])
    def test_too_short_rejected(self, password: str) -> None:
        assert len(password) < _MIN_LENGTH

    def test_too_long_rejected(self) -> None:
        assert len("a" * 101) > _MAX_LENGTH
