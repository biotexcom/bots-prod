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
        )
        assert "15" in text

    def test_result_busy(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="BUSY", seconds_talk=0
        )
        assert len(text) > 0

    def test_result_noanswer(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="NOANSWER", seconds_talk=0
        )
        assert len(text) > 0

    def test_result_fail(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="FAIL", seconds_talk=0
        )
        assert len(text) > 0

    def test_result_unknown(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="SOMETHING_ELSE", seconds_talk=0
        )
        assert len(text) > 0


class TestStatusIcon:
    def test_none_is_empty(self) -> None:
        assert BatchListTemplates.status_icon(None) == "\u2b1c"

    def test_answer_is_check(self) -> None:
        assert BatchListTemplates.status_icon("ANSWER") == "\u2705"

    def test_answer_ignores_retry_count(self) -> None:
        assert BatchListTemplates.status_icon("ANSWER", retry_count=1) == "\u2705"

    def test_noanswer_retry_0_shows_retry_icon(self) -> None:
        assert BatchListTemplates.status_icon("NOANSWER", retry_count=0) == "\U0001f504"

    def test_noanswer_retry_1_shows_unreached_icon(self) -> None:
        assert BatchListTemplates.status_icon("NOANSWER", retry_count=1) == "\U0001f4f5"

    def test_busy_retry_0_shows_retry_icon(self) -> None:
        assert BatchListTemplates.status_icon("BUSY", retry_count=0) == "\U0001f504"

    def test_busy_retry_1_shows_unreached_icon(self) -> None:
        assert BatchListTemplates.status_icon("BUSY", retry_count=1) == "\U0001f4f5"

    def test_fail_retry_0_shows_retry_icon(self) -> None:
        assert BatchListTemplates.status_icon("FAIL", retry_count=0) == "\U0001f504"

    def test_fail_retry_1_shows_unreached_icon(self) -> None:
        assert BatchListTemplates.status_icon("FAIL", retry_count=1) == "\U0001f4f5"

    def test_wrong_phone_shows_unreached(self) -> None:
        icon = BatchListTemplates.status_icon("WRONG_PHONE", retry_count=0)
        assert icon == "\U0001f4f5"

    def test_unknown_is_phone_off(self) -> None:
        assert BatchListTemplates.status_icon("WEIRD_STATE") == "\U0001f4f5"


class TestRetryButton:
    def test_btn_retry_call_exists(self) -> None:
        text = ContactCardTemplates.btn_retry_call()
        assert len(text) > 0
