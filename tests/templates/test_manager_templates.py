"""Tests for ManagerTemplates — Phase 27 unitalk_state texts."""

from call_bot.features.trainee.templates import ManagerTemplates


class TestCallResultTexts:
    def test_result_answer(self) -> None:
        text = ManagerTemplates.call_result_text(
            unitalk_state="ANSWER",
            seconds_talk=15,
        )
        assert "15" in text

    def test_result_busy(self) -> None:
        text = ManagerTemplates.call_result_text(unitalk_state="BUSY", seconds_talk=0)
        assert len(text) > 0

    def test_result_no_answer(self) -> None:
        text = ManagerTemplates.call_result_text(
            unitalk_state="NO_ANSWER", seconds_talk=0
        )
        assert len(text) > 0

    def test_result_cancel(self) -> None:
        text = ManagerTemplates.call_result_text(unitalk_state="CANCEL", seconds_talk=0)
        assert len(text) > 0

    def test_result_unknown(self) -> None:
        text = ManagerTemplates.call_result_text(
            unitalk_state="SOMETHING_ELSE", seconds_talk=0
        )
        assert len(text) > 0


class TestStatusIcon:
    def test_none_is_empty(self) -> None:
        assert ManagerTemplates.status_icon(None) == "\u2b1c"

    def test_answer_is_check(self) -> None:
        assert ManagerTemplates.status_icon("ANSWER") == "\u2705"

    def test_busy_is_check(self) -> None:
        assert ManagerTemplates.status_icon("BUSY") == "\u2705"

    def test_no_answer_is_phone_off(self) -> None:
        assert ManagerTemplates.status_icon("NO_ANSWER") == "\U0001f4f5"

    def test_cancel_is_phone_off(self) -> None:
        assert ManagerTemplates.status_icon("CANCEL") == "\U0001f4f5"

    def test_unknown_is_phone_off(self) -> None:
        assert ManagerTemplates.status_icon("WEIRD_STATE") == "\U0001f4f5"


class TestRetryButton:
    def test_btn_retry_call_exists(self) -> None:
        text = ManagerTemplates.btn_retry_call()
        assert len(text) > 0
