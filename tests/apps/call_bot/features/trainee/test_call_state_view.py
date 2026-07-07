"""Unit tests for the ContactState → UI decision module."""

from structlog.testing import capture_logs

from apps.call_bot.features.trainee.call_state_view import (
    button_style,
    is_processed,
    pending_confirm_disposition,
    selected_disposition,
)
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.enums import CallResult, Disposition


class TestSelectedDisposition:
    def test_none_when_empty(self) -> None:
        assert selected_disposition(ContactState()) is None

    def test_returns_enum_for_valid_value(self) -> None:
        state = ContactState(disposition=Disposition.NO_ANSWER.value)
        assert selected_disposition(state) is Disposition.NO_ANSWER

    def test_unknown_value_returns_none_and_warns(self) -> None:
        state = ContactState(disposition="not_a_real_disposition")
        with capture_logs() as logs:
            assert selected_disposition(state) is None
        assert any(e["event"] == "unknown_disposition" for e in logs)


class TestPendingConfirmDisposition:
    def test_valid_value(self) -> None:
        state = ContactState(pending_disposition="not_exists")
        assert pending_confirm_disposition(state) is Disposition.NOT_EXISTS

    def test_none(self) -> None:
        assert pending_confirm_disposition(ContactState()) is None

    def test_corrupt_value_self_heals(self) -> None:
        state = ContactState(pending_disposition="garbage_value")
        assert pending_confirm_disposition(state) is None


class TestIsProcessed:
    def test_false_without_disposition(self) -> None:
        assert is_processed(ContactState(result=CallResult.NOANSWER, cause=16)) is False

    def test_true_with_disposition(self) -> None:
        state = ContactState(disposition=Disposition.THINKING.value)
        assert is_processed(state) is True


class TestButtonStyle:
    def test_no_itog_is_primary(self) -> None:
        assert (
            button_style(ContactState(result=CallResult.ANSWER, cause=16)) == "primary"
        )

    def test_trash_itog_is_danger(self) -> None:
        state = ContactState(disposition=Disposition.WRONG_NUMBER.value)
        assert button_style(state) == "danger"

    def test_answered_non_trash_is_success(self) -> None:
        state = ContactState(
            result=CallResult.ANSWER, disposition=Disposition.WANTS_PROGRAM.value
        )
        assert button_style(state) == "success"

    def test_not_reached_with_itog_is_danger(self) -> None:
        state = ContactState(
            result=CallResult.NOANSWER, disposition=Disposition.NO_ANSWER.value
        )
        assert button_style(state) == "danger"


from apps.call_bot.features.trainee.call_state_view import (  # noqa: E402
    show_call_after_disposition,
    show_call_after_result,
)


class TestShowCallAfterResult:
    def test_answer_16_hides_call(self) -> None:
        assert show_call_after_result("ANSWER", 16) is False

    def test_fail_1_hides_call(self) -> None:
        assert show_call_after_result("FAIL", 1) is False

    def test_noanswer_keeps_call(self) -> None:
        assert show_call_after_result("NOANSWER", 16) is True


class TestShowCallAfterDisposition:
    def test_retryable_keeps_call(self) -> None:
        assert show_call_after_disposition(Disposition.NO_ANSWER) is True

    def test_terminal_hides_call(self) -> None:
        assert show_call_after_disposition(Disposition.WANTS_PROGRAM) is False
