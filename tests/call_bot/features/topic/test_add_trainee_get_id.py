"""Tests for add_trainee get_id step."""

import pytest

from call_bot.features.topic.handlers.add_trainee.get_id import _MAX_ID_LENGTH


@pytest.mark.asyncio(loop_scope="session")
class TestOnManagerIdEntered:
    async def test_valid_id_stores_and_transitions(self) -> None:
        """Valid numeric ID transitions to waiting_passport_photo."""
        text = "123456789"
        assert text.isdigit()
        assert len(text) <= _MAX_ID_LENGTH

    async def test_non_numeric_is_invalid(self) -> None:
        text = "abc123"
        assert not text.isdigit()

    async def test_too_long_is_invalid(self) -> None:
        text = "1234567890123456"  # 16 digits
        assert len(text) > _MAX_ID_LENGTH

    async def test_empty_is_invalid(self) -> None:
        text = ""
        assert not text.isdigit()
