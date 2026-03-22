"""Tests for trainee render functions."""

from unittest.mock import AsyncMock

from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.types import InlineKeyboardMarkup

from call_bot.errors import CallError
from call_bot.features.trainee.render import (
    CardFlags,
    _edit_or_send,
    build_batch_keyboard,
    build_card_keyboard,
    contact_button_style,
    format_batch_text,
    format_card_text,
)
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult

# --- contact_button_style ---


class TestContactButtonStyle:
    def test_not_called_is_primary(self) -> None:
        assert contact_button_style(ContactState()) == "primary"

    def test_answer_is_success(self) -> None:
        assert contact_button_style(ContactState(result=CallResult.ANSWER)) == "success"

    def test_noanswer_retry_available_is_primary(self) -> None:
        assert (
            contact_button_style(
                ContactState(result=CallResult.NOANSWER, retry_count=0)
            )
            == "primary"
        )

    def test_noanswer_retry_exhausted_is_danger(self) -> None:
        assert (
            contact_button_style(
                ContactState(result=CallResult.NOANSWER, retry_count=1)
            )
            == "danger"
        )

    def test_busy_retry_available_is_primary(self) -> None:
        assert (
            contact_button_style(ContactState(result=CallResult.BUSY, retry_count=0))
            == "primary"
        )

    def test_busy_retry_exhausted_is_danger(self) -> None:
        assert (
            contact_button_style(ContactState(result=CallResult.BUSY, retry_count=1))
            == "danger"
        )

    def test_fail_retry_exhausted_is_danger(self) -> None:
        assert (
            contact_button_style(ContactState(result=CallResult.FAIL, retry_count=1))
            == "danger"
        )

    def test_calling_is_primary(self) -> None:
        assert contact_button_style(ContactState(started_at=123.0)) == "primary"

    def test_wrong_phone_is_danger(self) -> None:
        assert (
            contact_button_style(ContactState(before_call_error=CallError.WRONG_PHONE))
            == "danger"
        )

    def test_sip_error_is_primary(self) -> None:
        assert (
            contact_button_style(
                ContactState(before_call_error=CallError.SIP_NOT_FOUND)
            )
            == "primary"
        )


# --- format_card_text ---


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


class TestFormatCardText:
    def test_initial_state_shows_call_button(self) -> None:
        kwargs = _default_card_kwargs()
        kwargs["name"] = "Anna"
        text, flags = format_card_text(
            **kwargs,
            state=ContactState(),
        )
        assert "+79001234567" in text
        assert "Anna" in text
        assert flags["show_call"] is True
        assert flags["is_calling"] is False
        assert flags["has_result"] is False

    def test_calling_state(self) -> None:
        _, flags = format_card_text(
            **_default_card_kwargs(),
            state=ContactState(started_at=1234567890.0),
        )
        assert flags["is_calling"] is True
        assert flags["show_call"] is False
        assert flags["show_back"] is False

    def test_result_answer_state(self) -> None:
        _, flags = format_card_text(
            **_default_card_kwargs(),
            state=ContactState(result=CallResult.ANSWER, seconds_talk=30),
        )
        assert flags["has_result"] is True
        assert flags["show_retry"] is False

    def test_result_noanswer_retry_available(self) -> None:
        _, flags = format_card_text(
            **_default_card_kwargs(),
            state=ContactState(result=CallResult.NOANSWER, retry_count=0),
        )
        assert flags["has_result"] is True
        assert flags["show_retry"] is True

    def test_result_noanswer_retry_exhausted(self) -> None:
        _, flags = format_card_text(
            **_default_card_kwargs(),
            state=ContactState(result=CallResult.NOANSWER, retry_count=1),
        )
        assert flags["has_result"] is True
        assert flags["show_retry"] is False
        assert flags["result_text"] is not None
        assert "следующему" in flags["result_text"] or "keyingi" in flags["result_text"]

    def test_error_wrong_phone_no_call_button(self) -> None:
        _, flags = format_card_text(
            **_default_card_kwargs(),
            state=ContactState(before_call_error=CallError.WRONG_PHONE),
        )
        assert flags["has_result"] is True
        assert flags["show_call"] is False

    def test_error_sip_shows_call_button(self) -> None:
        _, flags = format_card_text(
            **_default_card_kwargs(),
            state=ContactState(before_call_error=CallError.SIP_NOT_FOUND),
        )
        assert flags["has_result"] is True
        assert flags["show_call"] is True


# --- build_card_keyboard ---


class TestBuildCardKeyboard:
    def test_initial_state_has_call_and_back(self) -> None:
        flags: CardFlags = {
            "show_call": True,
            "show_retry": False,
            "is_calling": False,
            "show_back": True,
            "has_result": False,
            "result_text": None,
            "calling_text": None,
        }
        kb = build_card_keyboard(42, flags)
        buttons = [btn for row in kb.inline_keyboard for btn in row]
        assert len(buttons) == 2  # call + back

    def test_calling_state_no_buttons(self) -> None:
        flags: CardFlags = {
            "show_call": False,
            "show_retry": False,
            "is_calling": True,
            "show_back": False,
            "has_result": False,
            "result_text": None,
            "calling_text": None,
        }
        kb = build_card_keyboard(42, flags)
        assert len(kb.inline_keyboard) == 0

    def test_retry_available_shows_retry(self) -> None:
        flags: CardFlags = {
            "show_call": False,
            "show_retry": True,
            "is_calling": False,
            "show_back": True,
            "has_result": True,
            "result_text": "...",
            "calling_text": None,
        }
        kb = build_card_keyboard(42, flags)
        buttons = [btn for row in kb.inline_keyboard for btn in row]
        assert len(buttons) == 2  # retry + back


# --- build_batch_keyboard ---


class TestBuildBatchKeyboard:
    def test_buttons_are_numbered(self) -> None:
        batch = [10, 20, 30]
        states: dict[int, ContactState] = {}
        kb = build_batch_keyboard(batch, states, all_processed=False)
        contact_buttons = [
            btn
            for row in kb.inline_keyboard
            for btn in row
            if btn.callback_data and "contact" in btn.callback_data
        ]
        assert contact_buttons[0].text == "1"
        assert contact_buttons[1].text == "2"
        assert contact_buttons[2].text == "3"

    def test_all_processed_shows_new_batch_button(self) -> None:
        batch = [10]
        states = {10: ContactState(result=CallResult.ANSWER)}
        kb = build_batch_keyboard(batch, states, all_processed=True)
        last_row = kb.inline_keyboard[-1]
        assert any(
            "new_batch" in btn.callback_data for btn in last_row if btn.callback_data
        )

    def test_not_processed_no_new_batch_button(self) -> None:
        batch = [10]
        states: dict[int, ContactState] = {}
        kb = build_batch_keyboard(batch, states, all_processed=False)
        all_data = [
            btn.callback_data
            for row in kb.inline_keyboard
            for btn in row
            if btn.callback_data
        ]
        assert not any("new_batch" in d for d in all_data)

    def test_rows_of_five(self) -> None:
        batch = list(range(1, 12))  # 11 contacts
        states: dict[int, ContactState] = {}
        kb = build_batch_keyboard(batch, states, all_processed=False)
        assert len(kb.inline_keyboard) == 3  # 5 + 5 + 1


# --- format_batch_text ---


class TestFormatBatchText:
    def test_all_new_zero_processed(self) -> None:
        batch = [1, 2, 3]
        states: dict[int, ContactState] = {}
        _, flags = format_batch_text(batch, states)
        assert flags["count"] == 3
        assert flags["all_processed"] is False

    def test_all_processed(self) -> None:
        batch = [1, 2]
        states = {
            1: ContactState(result=CallResult.ANSWER),
            2: ContactState(result=CallResult.NOANSWER, retry_count=1),
        }
        _, flags = format_batch_text(batch, states)
        assert flags["all_processed"] is True


# --- _edit_or_send ---


class TestEditOrSend:
    async def test_edit_success(self) -> None:
        bot = AsyncMock()
        session = AsyncMock()
        kb = InlineKeyboardMarkup(inline_keyboard=[])
        await _edit_or_send(bot, 100, 999, "text", kb, session)
        bot.edit_message_text.assert_awaited_once()
        bot.send_message.assert_not_awaited()

    async def test_not_modified_is_ignored(self) -> None:
        bot = AsyncMock()
        bot.edit_message_text.side_effect = TelegramBadRequest(
            method="editMessageText",
            message="message is not modified",
        )
        session = AsyncMock()
        kb = InlineKeyboardMarkup(inline_keyboard=[])
        await _edit_or_send(bot, 100, 999, "text", kb, session)
        bot.send_message.assert_not_awaited()

    async def test_message_deleted_sends_new(self) -> None:
        bot = AsyncMock()
        bot.edit_message_text.side_effect = TelegramNotFound(
            method="editMessageText",
            message="message to edit not found",
        )
        new_msg = AsyncMock()
        new_msg.message_id = 1001
        bot.send_message.return_value = new_msg
        session = AsyncMock()
        kb = InlineKeyboardMarkup(inline_keyboard=[])
        await _edit_or_send(bot, 100, 999, "text", kb, session)
        bot.send_message.assert_awaited_once()
        session.save_msg_id.assert_awaited_once_with(100, 1001)

    async def test_bad_request_other_sends_new(self) -> None:
        bot = AsyncMock()
        bot.edit_message_text.side_effect = TelegramBadRequest(
            method="editMessageText",
            message="message can't be edited",
        )
        new_msg = AsyncMock()
        new_msg.message_id = 1002
        bot.send_message.return_value = new_msg
        session = AsyncMock()
        kb = InlineKeyboardMarkup(inline_keyboard=[])
        await _edit_or_send(bot, 100, 999, "text", kb, session)
        bot.send_message.assert_awaited_once()
        session.save_msg_id.assert_awaited_once_with(100, 1002)
