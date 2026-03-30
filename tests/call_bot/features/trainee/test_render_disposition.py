"""Tests for disposition-related render functions."""

from call_bot.errors import CallError
from call_bot.features.trainee.render import (
    _is_processed,
    build_card_keyboard,
    build_disposition_keyboard,
    format_card_text,
)
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult
from call_bot.models.render_flags import CardFlags


def _default_card_kwargs() -> dict:
    return {
        "phone": "+79001234567",
        "name": None,
        "city": None,
        "age": None,
        "height": None,
        "weight": None,
        "children_count": None,
        "cesarean_count": None,
        "blood_type": None,
    }


# --- format_card_text with disposition ---


class TestFormatCardTextDisposition:
    def test_format_card_text_answer_no_disposition(self) -> None:
        """ANSWER result, no disposition → show disposition buttons (answer type)."""
        _, flags = format_card_text(
            **_default_card_kwargs(),
            state=ContactState(result=CallResult.ANSWER, seconds_talk=30, cause=16),
            disposition=None,
        )
        assert flags.show_disposition is True
        assert flags.disposition_type == "answer"
        assert flags.show_back is False
        assert flags.has_result is True
        assert flags.selected_disposition is None
        assert flags.show_call is False

    def test_format_card_text_noanswer_no_disposition(self) -> None:
        """NOANSWER result, no disposition → show disposition buttons (not_reached type)."""
        _, flags = format_card_text(
            **_default_card_kwargs(),
            state=ContactState(result=CallResult.NOANSWER, cause=16),
            disposition=None,
        )
        assert flags.show_disposition is True
        assert flags.disposition_type == "not_reached"
        assert flags.show_back is False
        assert flags.has_result is True
        assert flags.selected_disposition is None
        assert flags.show_call is False

    def test_format_card_text_with_disposition(self) -> None:
        """ANSWER result with disposition → show selected disposition + back button."""
        _, flags = format_card_text(
            **_default_card_kwargs(),
            state=ContactState(result=CallResult.ANSWER, seconds_talk=30, cause=16),
            disposition="wants_program",
        )
        assert flags.selected_disposition is not None
        assert flags.show_back is True
        assert flags.show_disposition is False
        assert flags.has_result is True
        assert flags.show_call is False

    def test_format_card_text_system_error(self) -> None:
        """NOMONEY (system error) → no disposition, show call button."""
        _, flags = format_card_text(
            **_default_card_kwargs(),
            state=ContactState(result=CallResult.NOMONEY, cause=16),
            disposition=None,
        )
        assert flags.show_disposition is False
        assert flags.selected_disposition is None
        assert flags.show_call is True
        assert flags.has_result is True


# --- build_disposition_keyboard ---


class TestBuildDispositionKeyboard:
    def test_build_disposition_keyboard_answer(self) -> None:
        """Answer type → 6 buttons (one per row)."""
        kb = build_disposition_keyboard(42, "answer")
        assert len(kb.inline_keyboard) == 6
        # Each row has exactly 1 button
        for row in kb.inline_keyboard:
            assert len(row) == 1
        # All buttons have disposition action in callback_data
        for row in kb.inline_keyboard:
            assert row[0].callback_data is not None
            assert "disposition" in row[0].callback_data

    def test_build_disposition_keyboard_not_reached(self) -> None:
        """Not-reached type → 7 buttons (one per row)."""
        kb = build_disposition_keyboard(42, "not_reached")
        assert len(kb.inline_keyboard) == 7
        for row in kb.inline_keyboard:
            assert len(row) == 1
            assert row[0].callback_data is not None
            assert "disposition" in row[0].callback_data


# --- build_card_keyboard with disposition ---


class TestBuildCardKeyboardDisposition:
    def test_build_card_keyboard_with_disposition(self) -> None:
        """CardFlags with show_disposition=True → returns disposition keyboard."""
        flags = CardFlags(
            show_disposition=True,
            disposition_type="answer",
            has_result=True,
            show_back=False,
        )
        kb = build_card_keyboard(42, flags)
        # Should return answer disposition keyboard (6 buttons)
        assert len(kb.inline_keyboard) == 6
        for row in kb.inline_keyboard:
            assert row[0].callback_data is not None
            assert "disposition" in row[0].callback_data


# --- _is_processed with disposition ---


class TestIsProcessedDisposition:
    def test_is_processed_no_disposition(self) -> None:
        """Result set but no disposition → not processed."""
        state = ContactState(result=CallResult.ANSWER, cause=16)
        assert not _is_processed(state)

    def test_is_processed_with_disposition(self) -> None:
        """Result set + disposition → processed."""
        state = ContactState(result=CallResult.ANSWER, cause=16)
        assert _is_processed(state, "wants_program")

    def test_is_processed_wrong_phone(self) -> None:
        """WRONG_PHONE error → always processed (regardless of disposition)."""
        state = ContactState(before_call_error=CallError.WRONG_PHONE)
        assert _is_processed(state)
        assert _is_processed(state, None)

    def test_is_processed_noanswer_with_disposition(self) -> None:
        """NOANSWER + disposition → processed."""
        state = ContactState(result=CallResult.NOANSWER, cause=16)
        assert _is_processed(state, "no_answer")

    def test_is_processed_system_error_no_disposition(self) -> None:
        """System error (NOMONEY) + no disposition → not processed."""
        state = ContactState(result=CallResult.NOMONEY, cause=16)
        assert not _is_processed(state)
