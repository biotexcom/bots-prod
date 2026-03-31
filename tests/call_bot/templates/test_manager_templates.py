"""Tests for trainee templates — unitalk_state texts + status icons."""

from call_bot.features.trainee.templates import (
    BatchListTemplates,
    ContactCardTemplates,
)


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


class TestStatusIcon:
    def test_none_is_empty(self) -> None:
        assert BatchListTemplates.status_icon(None) == "\u2b1c"

    def test_answer_is_check(self) -> None:
        assert BatchListTemplates.status_icon("ANSWER") == "\u2705"

    def test_noanswer_shows_phone_off(self) -> None:
        assert BatchListTemplates.status_icon("NOANSWER") == "\U0001f4f5"

    def test_busy_shows_phone_off(self) -> None:
        assert BatchListTemplates.status_icon("BUSY") == "\U0001f4f5"

    def test_fail_shows_phone_off(self) -> None:
        assert BatchListTemplates.status_icon("FAIL") == "\U0001f4f5"

    def test_wrong_phone_shows_phone_off(self) -> None:
        assert BatchListTemplates.status_icon("WRONG_PHONE") == "\U0001f4f5"

    def test_unknown_is_phone_off(self) -> None:
        assert BatchListTemplates.status_icon("WEIRD_STATE") == "\U0001f4f5"
