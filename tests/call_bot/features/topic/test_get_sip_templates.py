"""Tests for GetSipTemplates."""

from call_bot.features.topic.templates.get_sip import GetSipTemplates


class TestGetSipTemplates:
    def test_ask_sip_returns_string(self) -> None:
        result = GetSipTemplates.ask_sip()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_invalid_sip_returns_string(self) -> None:
        result = GetSipTemplates.invalid_sip()
        assert isinstance(result, str)
        assert "⚠️" in result

    def test_trainee_saved_returns_string(self) -> None:
        result = GetSipTemplates.trainee_saved()
        assert isinstance(result, str)
        assert "✅" in result

    def test_send_text_returns_string(self) -> None:
        result = GetSipTemplates.send_text()
        assert isinstance(result, str)
        assert len(result) > 0
