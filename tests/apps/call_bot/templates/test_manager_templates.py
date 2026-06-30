"""Tests for trainee templates — unitalk_state texts + status icons."""

from apps.call_bot.features.trainee.templates import ContactCardTemplates


class TestCallResultTexts:
    def test_result_answer(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="ANSWER",
            seconds_talk=15,
            cause=16,
        )
        assert "15" in text

    def test_result_busy(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="BUSY",
            seconds_talk=0,
            cause=17,
        )
        assert len(text) > 0

    def test_result_noanswer(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="NOANSWER",
            seconds_talk=0,
            cause=16,
        )
        assert len(text) > 0

    def test_result_fail(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="FAIL",
            seconds_talk=0,
            cause=41,
        )
        assert len(text) > 0

    def test_result_unknown(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="SOMETHING_ELSE",
            seconds_talk=0,
            cause=0,
        )
        assert len(text) > 0
