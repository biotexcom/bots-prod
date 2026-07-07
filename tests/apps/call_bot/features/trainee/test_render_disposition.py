"""Tests for disposition-related render functions."""

from datetime import UTC, datetime

from apps.call_bot.features.trainee.call_state_view import is_processed
from apps.call_bot.features.trainee.render_card import (
    build_card_keyboard,
    build_disposition_keyboard,
    format_card_text,
)
from apps.call_bot.features.trainee.templates import DispositionTemplates
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.contact import Contact
from apps.call_bot.models.enums import (
    NOT_REACHED_DISPOSITIONS,
    STREAK_DISPOSITIONS,
    CallError,
    CallResult,
    Disposition,
)
from apps.call_bot.models.render_flags import CardFlags

_NOW = datetime.now(tz=UTC)


def _make_contact() -> Contact:
    return Contact(
        id=1,
        created_at=_NOW,
        updated_at=_NOW,
    )


# --- format_card_text with disposition ---


class TestFormatCardTextDisposition:
    def test_format_card_text_answer_no_disposition(self) -> None:
        """ANSWER result, no disposition -> show disposition buttons (answer type)."""
        _, flags = format_card_text(
            _make_contact(),
            ContactState(result=CallResult.ANSWER, seconds_talk=30, cause=16),
            None,
        )
        assert flags.show_disposition is True
        assert flags.disposition_type == "answer"
        assert flags.show_back is False
        assert flags.has_result is True
        assert flags.selected_disposition is None
        assert flags.show_call is False

    def test_format_card_text_noanswer_no_disposition(self) -> None:
        """NOANSWER, no disposition -> show disposition buttons (not_reached type)."""
        _, flags = format_card_text(
            _make_contact(),
            ContactState(result=CallResult.NOANSWER, cause=16),
            None,
        )
        assert flags.show_disposition is True
        assert flags.disposition_type == "not_reached"
        assert flags.show_back is False
        assert flags.has_result is True
        assert flags.selected_disposition is None
        assert flags.show_call is False

    def test_format_card_text_with_disposition(self) -> None:
        """ANSWER result with disposition -> show selected disposition + back button."""
        _, flags = format_card_text(
            _make_contact(),
            ContactState(result=CallResult.ANSWER, seconds_talk=30, cause=16),
            Disposition("wants_program"),
        )
        assert flags.selected_disposition is not None
        assert flags.show_back is True
        assert flags.show_disposition is False
        assert flags.has_result is True
        assert flags.show_call is False

    def test_format_card_text_system_error(self) -> None:
        """NOMONEY (system error) -> no disposition, show call button."""
        _, flags = format_card_text(
            _make_contact(),
            ContactState(result=CallResult.NOMONEY, cause=16),
            None,
        )
        assert flags.show_disposition is False
        assert flags.selected_disposition is None
        assert flags.show_call is True
        assert flags.has_result is True


# --- build_disposition_keyboard ---


class TestBuildDispositionKeyboard:
    def test_build_disposition_keyboard_answer(self) -> None:
        """Answer type -> 6 buttons (one per row)."""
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
        """obzvon-1 §4.3: not-reached type -> exactly 4 buttons, merged order."""
        kb = build_disposition_keyboard(42, "not_reached")
        assert len(kb.inline_keyboard) == 4
        values = [
            row[0].callback_data.split(":")[-1] for row in kb.inline_keyboard
        ]
        assert values == ["no_answer", "blocked", "not_exists", "wrong_number"]

    def test_legacy_dispositions_survive_in_enum(self) -> None:
        """LEGACY busy/phone_off/unavailable stay readable (old rows, stale kb)."""
        for legacy in (
            Disposition.BUSY,
            Disposition.PHONE_OFF,
            Disposition.UNAVAILABLE,
        ):
            assert legacy in NOT_REACHED_DISPOSITIONS
            assert legacy in STREAK_DISPOSITIONS


# --- build_card_keyboard with disposition ---


class TestBuildCardKeyboardDisposition:
    def test_build_card_keyboard_with_disposition(self) -> None:
        """CardFlags with show_disposition=True -> returns disposition keyboard."""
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


# --- is_processed with disposition ---


class TestIsProcessedDisposition:
    def test_is_processed_result_without_disposition(self) -> None:
        """Non-system result but no итог -> NOT processed (the bug fix)."""
        state = ContactState(result=CallResult.ANSWER, cause=16)
        assert not is_processed(state)

    def test_is_processed_noanswer_without_disposition(self) -> None:
        """NOANSWER, no итог -> NOT processed."""
        state = ContactState(result=CallResult.NOANSWER, cause=16)
        assert not is_processed(state)

    def test_is_processed_wrong_phone_without_disposition(self) -> None:
        """WRONG_PHONE error alone (no итог) -> NOT processed."""
        state = ContactState(before_call_error=CallError.WRONG_PHONE)
        assert not is_processed(state)

    def test_is_processed_with_disposition(self) -> None:
        """Any итог set -> processed."""
        state = ContactState(result=CallResult.ANSWER, cause=16, disposition="thinking")
        assert is_processed(state)

    def test_is_processed_system_error(self) -> None:
        """System error (NOMONEY), no итог -> not processed."""
        state = ContactState(result=CallResult.NOMONEY, cause=16)
        assert not is_processed(state)

    def test_is_processed_no_result(self) -> None:
        """No result -> not processed."""
        state = ContactState()
        assert not is_processed(state)


# --- DispositionTemplates button texts ---


class TestDispositionTexts:
    def test_phone_off_says_abonent(self) -> None:
        text = DispositionTemplates.btn_phone_off()
        assert "Абонент" in text or "Abonent" in text

    def test_unavailable_says_abonent(self) -> None:
        text = DispositionTemplates.btn_unavailable()
        assert "Абонент" in text or "Abonent" in text

    def test_blocked_says_nomer(self) -> None:
        text = DispositionTemplates.btn_blocked()
        assert "Номер" in text or "Raqam" in text
