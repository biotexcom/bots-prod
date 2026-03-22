"""Tests for GetPasswordTemplates."""

from call_bot.features.topic.templates.get_password import GetPasswordTemplates


class TestGetPasswordTemplates:
    def test_ask_password_returns_string(self) -> None:
        result = GetPasswordTemplates.ask_password()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_invalid_password_returns_string(self) -> None:
        result = GetPasswordTemplates.invalid_password()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_trainee_saved_returns_string(self) -> None:
        result = GetPasswordTemplates.trainee_saved()
        assert isinstance(result, str)
        assert "✅" in result

    def test_send_text_returns_string(self) -> None:
        result = GetPasswordTemplates.send_text()
        assert isinstance(result, str)
        assert len(result) > 0
