"""Tests for trainee render functions."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotFound,
)
from aiogram.types import InlineKeyboardMarkup

from apps.call_bot.features.trainee.call_state_view import button_style, is_processed
from apps.call_bot.features.trainee.callbacks import TraineeAction
from apps.call_bot.features.trainee.render_batch import (
    build_batch_keyboard,
    format_batch_text,
)
from apps.call_bot.features.trainee.render_card import (
    _edit_message,
    build_card_keyboard,
    format_card_text,
)
from apps.call_bot.features.trainee.templates.contact_card import ContactCardTemplates
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.contact import Contact
from apps.call_bot.models.contact_phone import ContactPhone
from apps.call_bot.models.enums import (
    ANSWER_DISPOSITIONS,
    BloodType,
    CallError,
    CallResult,
    City,
    Disposition,
)
from apps.call_bot.models.render_flags import CardFlags

_NOW = datetime.now(tz=UTC)


def _make_contact(
    *,
    name: str | None = None,
    city: City | None = None,
    age: int | None = None,
    height: int | None = None,
    weight: int | None = None,
    children_count: int | None = None,
    cesarean_count: None = None,
    blood_type: BloodType | None = None,
) -> Contact:
    return Contact(
        id=1,
        name=name,
        city=city,
        age=age,
        height=height,
        weight=weight,
        children_count=children_count,
        cesarean_count=cesarean_count,
        blood_type=blood_type,
        created_at=_NOW,
        updated_at=_NOW,
    )


def _make_phones(phone: str = "+79001234567") -> list[ContactPhone]:
    return [
        ContactPhone(
            id=1,
            contact_id=1,
            phone=phone,
            is_primary=True,
            created_at=_NOW,
        ),
    ]


# --- button_style ---


class TestContactButtonStyle:
    """Colour by disposition precedence: blue → trash-red → green → red."""

    @pytest.mark.parametrize(
        "state",
        [
            ContactState(),  # not called
            ContactState(started_at=123.0, phone="+998901112233"),  # calling
            ContactState(result=CallResult.ANSWER),  # answered, no итог
            ContactState(result=CallResult.NOANSWER),  # not reached, no итог
            ContactState(result=CallResult.NOMONEY),  # system error, no итог
            ContactState(result=CallResult.UNKNOWN),  # unknown, no итог
            ContactState(before_call_error=CallError.WRONG_PHONE),  # wrong phone
            ContactState(before_call_error=CallError.SIP_NOT_FOUND),  # sip error
        ],
    )
    def test_blue_until_disposition(self, state: ContactState) -> None:
        assert button_style(state) == "primary"

    def test_red_for_trash_disposition(self) -> None:
        state = ContactState(disposition=Disposition.WRONG_NUMBER.value)
        assert button_style(state) == "danger"

    def test_green_when_reached_and_not_trashed(self) -> None:
        state = ContactState(
            result=CallResult.ANSWER, disposition=Disposition.WANTS_PROGRAM.value
        )
        assert button_style(state) == "success"

    def test_red_for_not_reached_disposition(self) -> None:
        state = ContactState(
            result=CallResult.NOANSWER, disposition=Disposition.NO_ANSWER.value
        )
        assert button_style(state) == "danger"

    def test_red_when_reached_but_trashed(self) -> None:
        # Precedence: trash arm wins over the ANSWER/green arm.
        state = ContactState(
            result=CallResult.ANSWER, disposition=Disposition.REJECTED.value
        )
        assert button_style(state) == "danger"


# --- format_card_text ---


class TestFormatCardText:
    def test_initial_state_shows_call_button(self) -> None:
        contact = _make_contact(name="Anna")
        phones = _make_phones()
        text, flags = format_card_text(contact, ContactState(), phones=phones)
        assert "+79001234567" in text
        assert "Anna" in text
        assert flags.show_call is True
        assert flags.is_calling is False
        assert flags.has_result is False

    def test_calling_state(self) -> None:
        _, flags = format_card_text(
            _make_contact(),
            ContactState(started_at=1234567890.0),
        )
        assert flags.is_calling is True
        assert flags.show_call is False
        assert flags.show_back is False

    def test_result_answer_state(self) -> None:
        _, flags = format_card_text(
            _make_contact(),
            ContactState(result=CallResult.ANSWER, seconds_talk=30, cause=16),
        )
        assert flags.has_result is True

    def test_result_noanswer(self) -> None:
        _, flags = format_card_text(
            _make_contact(),
            ContactState(result=CallResult.NOANSWER, cause=16),
        )
        assert flags.has_result is True
        assert flags.result_text is not None

    def test_error_wrong_phone_no_call_button(self) -> None:
        _, flags = format_card_text(
            _make_contact(),
            ContactState(before_call_error=CallError.WRONG_PHONE),
        )
        assert flags.has_result is True
        assert flags.show_call is False

    def test_error_sip_not_found_shows_call_button(self) -> None:
        _, flags = format_card_text(
            _make_contact(),
            ContactState(before_call_error=CallError.SIP_NOT_FOUND),
        )
        assert flags.has_result is True
        assert flags.show_call is True

    def test_result_nomoney_shows_call_button(self) -> None:
        _, flags = format_card_text(
            _make_contact(),
            ContactState(result=CallResult.NOMONEY, cause=16),
        )
        assert flags.has_result is True
        assert flags.show_call is True

    def test_result_unknown_shows_disposition(self) -> None:
        _, flags = format_card_text(
            _make_contact(),
            ContactState(result=CallResult.UNKNOWN, cause=99),
        )
        assert flags.has_result is True
        assert flags.show_disposition is True

    def test_result_answer_shows_disposition(self) -> None:
        _, flags = format_card_text(
            _make_contact(),
            ContactState(result=CallResult.ANSWER, seconds_talk=10, cause=16),
        )
        assert flags.has_result is True
        assert flags.show_disposition is True
        assert flags.show_call is False

    def test_disposition_selected_shows_section_headers(self) -> None:
        from apps.call_bot.features.trainee.templates import ContactCardTemplates

        contact = _make_contact()
        state = ContactState(result=CallResult.BUSY, cause=17)
        _, flags = format_card_text(contact, state, disposition=Disposition.BUSY)
        assert flags.has_result is True
        assert flags.selected_disposition is not None
        assert flags.result_text is not None
        assert flags.result_text.startswith(ContactCardTemplates.section_call_result())
        assert flags.selected_disposition.startswith(
            ContactCardTemplates.section_your_choice()
        )

    def test_no_headers_when_disposition_not_selected(self) -> None:
        from apps.call_bot.features.trainee.templates import ContactCardTemplates

        contact = _make_contact()
        state = ContactState(result=CallResult.BUSY, cause=17)
        _, flags = format_card_text(contact, state)
        assert flags.has_result is True
        assert flags.show_disposition is True
        assert flags.result_text is not None
        assert not flags.result_text.startswith(
            ContactCardTemplates.section_call_result()
        )

    def test_buttons_state_shows_bold_not_reached_header(self) -> None:
        _, flags = format_card_text(
            _make_contact(),
            ContactState(result=CallResult.NOANSWER, cause=16),
        )
        assert flags.result_text == ContactCardTemplates.header_not_reached()

    def test_buttons_state_shows_bold_answered_header(self) -> None:
        _, flags = format_card_text(
            _make_contact(),
            ContactState(result=CallResult.ANSWER, seconds_talk=30, cause=16),
        )
        assert flags.result_text == ContactCardTemplates.header_answered(30)

    def test_state2_keeps_plain_combo_text(self) -> None:
        _, flags = format_card_text(
            _make_contact(),
            ContactState(result=CallResult.NOANSWER, cause=16),
            disposition=Disposition.NO_ANSWER,
        )
        assert flags.result_text is not None
        assert flags.result_text.startswith(
            ContactCardTemplates.section_call_result()
        )
        assert "Не дозвонилась" in flags.result_text


# --- build_card_keyboard ---


class TestBuildCardKeyboard:
    def test_initial_state_has_call_and_back(self) -> None:
        flags = CardFlags(show_call=True)
        kb = build_card_keyboard(42, flags)
        buttons = [btn for row in kb.inline_keyboard for btn in row]
        assert len(buttons) == 2  # call + back

    def test_calling_state_has_refresh_only(self) -> None:
        flags = CardFlags(is_calling=True, show_back=False)
        kb = build_card_keyboard(42, flags)
        assert len(kb.inline_keyboard) == 1

    def test_wrong_phone_error_card_has_back_only(self) -> None:
        # WRONG_PHONE: no call button, only "◀️ К списку".
        _, flags = format_card_text(
            _make_contact(),
            ContactState(before_call_error=CallError.WRONG_PHONE),
        )
        kb = build_card_keyboard(42, flags)
        buttons = [btn for row in kb.inline_keyboard for btn in row]
        assert len(buttons) == 1
        assert buttons[0].callback_data == TraineeAction(action="back").pack()

    def test_sip_error_card_has_call_and_back(self) -> None:
        # SIP_NOT_FOUND / SIP_BUSY / API_DOWN: call + back.
        _, flags = format_card_text(
            _make_contact(),
            ContactState(before_call_error=CallError.SIP_NOT_FOUND),
        )
        kb = build_card_keyboard(42, flags)
        datas = [btn.callback_data for row in kb.inline_keyboard for btn in row]
        assert TraineeAction(action="call", contact_id=42).pack() in datas
        assert TraineeAction(action="back").pack() in datas


# --- build_batch_keyboard ---


class TestBuildBatchKeyboard:
    def test_db_contacts_show_position_numbers(self) -> None:
        batch = [10, 20, 30]
        states: dict[int, ContactState] = {}
        kb = build_batch_keyboard(batch, states)
        contact_buttons = [
            btn
            for row in kb.inline_keyboard
            for btn in row
            if btn.callback_data and "contact" in btn.callback_data
        ]
        assert [btn.text for btn in contact_buttons] == ["1", "2", "3"]

    def test_next_batch_button_always_present_when_processed(self) -> None:
        batch = [10]
        states = {10: ContactState(result=CallResult.ANSWER)}
        kb = build_batch_keyboard(batch, states)
        last_row = kb.inline_keyboard[-1]
        assert any(
            "next_batch" in btn.callback_data for btn in last_row if btn.callback_data
        )

    def test_next_batch_button_also_present_when_unprocessed(self) -> None:
        # The single merged button is ALWAYS rendered (the handler dispatches on
        # state); old new_batch / refresh_batch actions are gone.
        batch = [10]
        states: dict[int, ContactState] = {}
        kb = build_batch_keyboard(batch, states)
        all_data = [
            btn.callback_data
            for row in kb.inline_keyboard
            for btn in row
            if btn.callback_data
        ]
        assert any("next_batch" in d for d in all_data)
        assert not any("new_batch" in d for d in all_data)
        assert not any("refresh_batch" in d for d in all_data)

    def test_rows_of_five(self) -> None:
        batch = list(range(1, 12))  # 11 contacts
        states: dict[int, ContactState] = {}
        kb = build_batch_keyboard(batch, states)
        assert len(kb.inline_keyboard) == 4  # 5 + 5 + 1 contacts + next_batch row

    def test_add_contact_button_with_webapp_url(self) -> None:
        """Batch keyboard includes add_contact callback button when webapp_url set."""
        kb = build_batch_keyboard(
            [1, 2],
            {},
            webapp_url="https://example.com/webapp",
        )
        buttons = [btn for row in kb.inline_keyboard for btn in row]
        add_btn = [
            b for b in buttons if b.callback_data and "add_contact" in b.callback_data
        ]
        assert len(add_btn) == 1

    def test_no_add_button_without_webapp_url(self) -> None:
        """No add-contact button when webapp_url is empty."""
        kb = build_batch_keyboard([1, 2], {}, webapp_url="")
        buttons = [btn for row in kb.inline_keyboard for btn in row]
        add_btn = [b for b in buttons if b.web_app is not None]
        assert len(add_btn) == 0

    def test_add_button_default_no_webapp_url(self) -> None:
        """Default (no webapp_url param) — no add button."""
        kb = build_batch_keyboard([1, 2], {})
        buttons = [btn for row in kb.inline_keyboard for btn in row]
        add_btn = [b for b in buttons if b.web_app is not None]
        assert len(add_btn) == 0


# --- format_batch_text ---


class TestFormatBatchText:
    def test_all_new_zero_processed(self) -> None:
        batch = [1, 2, 3]
        states: dict[int, ContactState] = {}
        _, flags = format_batch_text(batch, states)
        assert flags.count == 3
        assert flags.all_processed is False

    def test_not_all_processed_until_disposition(self) -> None:
        """Called-without-итог keeps the batch NOT all-processed (the bug fix)."""
        batch = [1, 2]
        states = {
            1: ContactState(disposition=Disposition.NO_ANSWER.value),
            2: ContactState(result=CallResult.ANSWER),  # called, no итог
        }
        _, flags = format_batch_text(batch, states)
        assert flags.all_processed is False

    def test_all_processed_when_every_id_has_disposition(self) -> None:
        batch = [1, 2]
        states = {
            1: ContactState(disposition=Disposition.NO_ANSWER.value),
            2: ContactState(disposition=Disposition.WANTS_PROGRAM.value),
        }
        _, flags = format_batch_text(batch, states)
        assert flags.all_processed is True


# --- _edit_message ---


# Phase S1b: _edit_message now delegates to libs.telegram.edit_message.
# Logger lives in the libs module — patches target it.
_MODULE = "libs.telegram.edit_message"


class TestEditMessage:
    async def test_edit_success(self) -> None:
        bot = AsyncMock()
        kb = InlineKeyboardMarkup(inline_keyboard=[])
        await _edit_message(bot, 100, 999, "text", kb)
        bot.edit_message_text.assert_awaited_once_with(
            "text",
            chat_id=100,
            message_id=999,
            reply_markup=kb,
            parse_mode="HTML",
        )
        bot.send_message.assert_not_awaited()
        bot.delete_message.assert_not_awaited()

    async def test_not_modified_logs_debug_and_returns(self) -> None:
        bot = AsyncMock()
        bot.edit_message_text.side_effect = TelegramBadRequest(
            method=AsyncMock(),
            message="Bad Request: message is not modified",
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[])

        with patch(f"{_MODULE}.logger") as mock_logger:
            await _edit_message(bot, 100, 999, "text", kb)

        bot.send_message.assert_not_awaited()
        bot.delete_message.assert_not_awaited()
        mock_logger.debug.assert_called_once()
        assert mock_logger.debug.call_args.args[0] == "edit_message_not_modified"
        mock_logger.warning.assert_not_called()

    async def test_not_found_logs_warning_and_returns(self) -> None:
        bot = AsyncMock()
        bot.edit_message_text.side_effect = TelegramNotFound(
            method=AsyncMock(),
            message="Bad Request: message to edit not found",
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[])

        with patch(f"{_MODULE}.logger") as mock_logger:
            await _edit_message(bot, 100, 999, "text", kb)

        bot.send_message.assert_not_awaited()
        bot.delete_message.assert_not_awaited()
        mock_logger.warning.assert_called_once()
        assert mock_logger.warning.call_args.args[0] == "edit_message_not_found"
        mock_logger.debug.assert_not_called()

    async def test_bad_request_logs_warning_and_returns(self) -> None:
        bot = AsyncMock()
        bot.edit_message_text.side_effect = TelegramBadRequest(
            method=AsyncMock(),
            message="Bad Request: message can't be edited",
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[])

        with patch(f"{_MODULE}.logger") as mock_logger:
            await _edit_message(bot, 100, 999, "text", kb)

        bot.send_message.assert_not_awaited()
        bot.delete_message.assert_not_awaited()
        mock_logger.warning.assert_called_once()
        assert mock_logger.warning.call_args.args[0] == "edit_message_bad_request"
        mock_logger.debug.assert_not_called()

    async def test_forbidden_propagates_for_global_handler(self) -> None:
        """PM-S5c-5: bot-blocked surfaces — must NOT be swallowed."""
        bot = AsyncMock()
        bot.edit_message_text.side_effect = TelegramForbiddenError(
            method=AsyncMock(),
            message="Forbidden: bot was blocked by the user",
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[])

        with pytest.raises(TelegramForbiddenError):
            await _edit_message(bot, 100, 999, "text", kb)

        bot.send_message.assert_not_awaited()
        bot.delete_message.assert_not_awaited()

    async def test_network_error_propagates(self) -> None:
        """TelegramNetworkError is NOT caught — propagates so outer
        fire-and-forget callback logs via exc_info. Pre-existing behaviour."""
        bot = AsyncMock()
        bot.edit_message_text.side_effect = TelegramNetworkError(
            method=AsyncMock(),
            message="Request timeout error",
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[])

        with pytest.raises(TelegramNetworkError):
            await _edit_message(bot, 100, 999, "text", kb)

        bot.send_message.assert_not_awaited()
        bot.delete_message.assert_not_awaited()


# --- show_call by (state, cause) composite key ---


class TestFormatCardTextComposite:
    """show_call flag determined by (state, cause) composite key.

    Non-system results now show disposition buttons instead of show_call.
    System errors (NOMONEY, BUSYOUT) still use show_call.
    """

    @pytest.mark.parametrize(
        ("result", "cause", "expected_show_call"),
        [
            # System errors -- show_call applies
            (CallResult.NOMONEY, 16, True),
            (CallResult.BUSYOUT, 16, True),
        ],
    )
    def test_show_call_system_errors(
        self,
        result: CallResult,
        cause: int,
        expected_show_call: bool,
    ) -> None:
        state = ContactState(result=result, seconds_talk=0, cause=cause)
        _, flags = format_card_text(_make_contact(), state)
        assert flags.show_call is expected_show_call
        assert flags.show_disposition is False
        assert flags.has_result is True

    @pytest.mark.parametrize(
        ("result", "cause"),
        [
            (CallResult.ANSWER, 16),
            (CallResult.NOANSWER, 16),
            (CallResult.BUSY, 17),
            (CallResult.FAIL, 41),
            (CallResult.FAIL, 1),
            (CallResult.UNKNOWN, 99),
        ],
    )
    def test_non_system_results_show_disposition(
        self,
        result: CallResult,
        cause: int,
    ) -> None:
        """Non-system results show disposition buttons, not call button."""
        state = ContactState(result=result, seconds_talk=0, cause=cause)
        _, flags = format_card_text(_make_contact(), state)
        assert flags.show_disposition is True
        assert flags.show_call is False
        assert flags.has_result is True


# --- pre-call error show_call ---


class TestPreCallErrorShowCall:
    def test_sip_not_found_shows_call_button(self) -> None:
        state = ContactState(before_call_error=CallError.SIP_NOT_FOUND)
        _, flags = format_card_text(_make_contact(), state)
        assert flags.show_call is True

    def test_sip_busy_still_shows_call_button(self) -> None:
        state = ContactState(before_call_error=CallError.SIP_BUSY)
        _, flags = format_card_text(_make_contact(), state)
        assert flags.show_call is True


# --- build_card_keyboard refresh button ---


class TestBuildCardKeyboardRefresh:
    def test_calling_state_has_refresh_button(self) -> None:
        flags = CardFlags(is_calling=True, show_back=False)
        kb = build_card_keyboard(42, flags)
        buttons = [btn for row in kb.inline_keyboard for btn in row]
        assert len(buttons) == 1
        assert "\U0001f504" in buttons[0].text
        assert buttons[0].callback_data is not None
        assert "refresh" in buttons[0].callback_data

    def test_non_calling_state_no_refresh_button(self) -> None:
        flags = CardFlags(show_call=True)
        kb = build_card_keyboard(42, flags)
        all_texts = [btn.text for row in kb.inline_keyboard for btn in row]
        assert not any("\U0001f504" in t for t in all_texts)


# --- show_call changes (NOMONEY + SIP_NOT_FOUND now allow call) ---


class TestShowCallChanges:
    def test_nomoney_now_shows_call_button(self) -> None:
        state = ContactState(result=CallResult.NOMONEY, cause=16)
        _, flags = format_card_text(_make_contact(), state)
        assert flags.show_call is True

    def test_sip_not_found_now_shows_call_button(self) -> None:
        state = ContactState(before_call_error=CallError.SIP_NOT_FOUND)
        _, flags = format_card_text(_make_contact(), state)
        assert flags.show_call is True

    def test_fail_1_shows_disposition_not_call(self) -> None:
        """FAIL/1 is non-system -> shows disposition buttons, not call button."""
        state = ContactState(result=CallResult.FAIL, cause=1)
        _, flags = format_card_text(_make_contact(), state)
        assert flags.show_call is False
        assert flags.show_disposition is True


# --- is_processed ---


class TestIsProcessed:
    """Готово (processed) iff a disposition (итог) is set — nothing else."""

    def test_no_disposition_not_processed(self) -> None:
        assert is_processed(ContactState()) is False

    def test_answered_without_disposition_not_processed(self) -> None:
        # THE bug fix: called (ANSWER) but no итог chosen → still NOT done.
        assert is_processed(ContactState(result=CallResult.ANSWER)) is False

    def test_noanswer_without_disposition_not_processed(self) -> None:
        assert is_processed(ContactState(result=CallResult.NOANSWER)) is False

    def test_busy_without_disposition_not_processed(self) -> None:
        assert is_processed(ContactState(result=CallResult.BUSY, cause=17)) is False

    def test_fail_without_disposition_not_processed(self) -> None:
        assert is_processed(ContactState(result=CallResult.FAIL, cause=1)) is False

    def test_nomoney_not_processed(self) -> None:
        """NOMONEY = system error, no итог → not processed."""
        assert is_processed(ContactState(result=CallResult.NOMONEY, cause=16)) is False

    def test_busyout_not_processed(self) -> None:
        """BUSYOUT = system error (all lines busy), no итог → not processed."""
        assert is_processed(ContactState(result=CallResult.BUSYOUT, cause=16)) is False

    def test_wrong_phone_without_disposition_not_processed(self) -> None:
        # Wrong phone alone is no longer "done" — only a disposition is.
        state = ContactState(before_call_error=CallError.WRONG_PHONE)
        assert is_processed(state) is False

    def test_calling_not_processed(self) -> None:
        assert is_processed(ContactState(started_at=123.0)) is False

    def test_any_dispositionis_processed(self) -> None:
        state = ContactState(disposition=Disposition.NO_ANSWER.value)
        assert is_processed(state) is True

    def test_disposition_even_on_system_erroris_processed(self) -> None:
        state = ContactState(
            result=CallResult.NOMONEY, disposition=Disposition.NOT_TALKED.value
        )
        assert is_processed(state) is True


# --- format_batch_text NOMONEY not counted as processed ---


class TestFormatBatchTextNomoney:
    def test_nomoney_not_counted_as_processed(self) -> None:
        batch = [1, 2]
        states = {
            1: ContactState(result=CallResult.ANSWER, cause=16),
            2: ContactState(result=CallResult.NOMONEY, cause=16),
        }
        _, flags = format_batch_text(batch, states)
        assert flags.all_processed is False

    def test_all_processed_excludes_nomoney(self) -> None:
        batch = [1]
        states = {1: ContactState(result=CallResult.NOMONEY, cause=16)}
        _, flags = format_batch_text(batch, states)
        assert flags.all_processed is False

    def test_busyout_not_counted_as_processed(self) -> None:
        batch = [1, 2]
        states = {
            1: ContactState(result=CallResult.ANSWER, cause=16),
            2: ContactState(result=CallResult.BUSYOUT, cause=16),
        }
        _, flags = format_batch_text(batch, states)
        assert flags.all_processed is False


# --- call button visibility after disposition ---


class TestCallButtonAfterDisposition:
    """Verify show_call flag for every disposition after selecting it."""

    @pytest.mark.parametrize(
        ("disposition", "expect_call"),
        [
            (Disposition.NOT_TALKED, True),
            (Disposition.NO_AUDIO, True),
            (Disposition.NO_ANSWER, True),
            (Disposition.BUSY, True),
            (Disposition.PHONE_OFF, False),
            (Disposition.UNAVAILABLE, False),
            (Disposition.BLOCKED, False),
            (Disposition.REJECTED, False),
            (Disposition.WRONG_GENDER, False),
            (Disposition.NOT_EXISTS, False),
            (Disposition.WRONG_NUMBER, False),
            (Disposition.WANTS_PROGRAM, False),
            (Disposition.THINKING, False),
        ],
    )
    def test_call_button_after_disposition(
        self,
        disposition: Disposition,
        expect_call: bool,
    ) -> None:
        """Call button shown only for retryable dispositions after selecting."""
        result = (
            CallResult.ANSWER
            if disposition in ANSWER_DISPOSITIONS
            else CallResult.NOANSWER
        )
        cause = 17 if disposition == Disposition.BUSY else 16
        state = ContactState(result=result, seconds_talk=0, cause=cause)
        contact = _make_contact()
        _, flags = format_card_text(contact, state, disposition=disposition)
        assert flags.show_call is expect_call
        assert flags.show_back is True


# --- CardFlags.show_edit ---


class TestCardFlagsShowEdit:
    def test_default_false(self) -> None:
        flags = CardFlags()
        assert flags.show_edit is False

    def test_explicit_true(self) -> None:
        flags = CardFlags(show_edit=True)
        assert flags.show_edit is True


# --- ContactCardTemplates.btn_edit ---


class TestBtnEditTemplate:
    def test_btn_edit_russian(self) -> None:
        from libs.core.i18n import _lang_var

        _lang_var.set("ru")
        text = ContactCardTemplates.btn_edit()
        assert "Изменить" in text
        assert "✏️" in text

    def test_btn_edit_uzbek(self) -> None:
        from libs.core.i18n import _lang_var

        _lang_var.set("uz")
        text = ContactCardTemplates.btn_edit()
        assert "O'zgartirish" in text


# --- format_card_text show_edit ---


class TestFormatCardTextShowEdit:
    """Tests for ✏️ button visibility based on answered flag."""

    def test_calling_answered_shows_edit(self) -> None:
        """CALLING + answered=True → show_edit=True."""
        contact = _make_contact(name="Test")
        state = ContactState(started_at=1000.0, answered=True)
        _, flags = format_card_text(contact, state, phones=_make_phones())
        assert flags.show_edit is True
        assert flags.is_calling is True

    def test_calling_not_answered_no_edit(self) -> None:
        """CALLING + answered=False → show_edit=False."""
        contact = _make_contact(name="Test")
        state = ContactState(started_at=1000.0, answered=False)
        _, flags = format_card_text(contact, state, phones=_make_phones())
        assert flags.show_edit is False

    def test_done_answer_disposition_buttons_no_edit(self) -> None:
        """DONE (ANSWER) + no disposition → disposition buttons, no edit."""
        contact = _make_contact(name="Test")
        state = ContactState(
            result=CallResult.ANSWER,
            seconds_talk=10,
            cause=16,
            answered=True,
        )
        _, flags = format_card_text(contact, state, phones=_make_phones())
        assert flags.show_disposition is True
        assert flags.show_edit is False

    def test_done_answer_retryable_disposition_shows_edit(self) -> None:
        """DONE (ANSWER) + retryable disposition selected → show_edit=True."""
        contact = _make_contact(name="Test")
        state = ContactState(
            result=CallResult.ANSWER,
            seconds_talk=10,
            cause=16,
            answered=True,
        )
        _, flags = format_card_text(
            contact,
            state,
            Disposition.NOT_TALKED,
            phones=_make_phones(),
        )
        assert flags.show_edit is True
        assert flags.show_call is True

    def test_done_disposition_not_answered_no_edit(self) -> None:
        """DONE + disposition selected + answered=False → no edit."""
        contact = _make_contact(name="Test")
        state = ContactState(
            result=CallResult.ANSWER,
            seconds_talk=10,
            cause=16,
            answered=False,
        )
        _, flags = format_card_text(
            contact,
            state,
            Disposition.NOT_TALKED,
            phones=_make_phones(),
        )
        assert flags.show_edit is False
        assert flags.show_call is True

    def test_done_answer_nonretryable_disposition_shows_edit(self) -> None:
        """DONE (ANSWER) + non-retryable disposition → show_edit=True, no call."""
        contact = _make_contact(name="Test")
        state = ContactState(
            result=CallResult.ANSWER,
            seconds_talk=10,
            cause=16,
            answered=True,
        )
        _, flags = format_card_text(
            contact,
            state,
            Disposition.WANTS_PROGRAM,
            phones=_make_phones(),
        )
        assert flags.show_edit is True
        assert flags.show_call is False

    def test_done_noanswer_no_edit(self) -> None:
        """DONE (NOANSWER) → no edit when answered=False."""
        contact = _make_contact(name="Test")
        state = ContactState(result=CallResult.NOANSWER, cause=16, answered=False)
        _, flags = format_card_text(contact, state, phones=_make_phones())
        assert flags.show_edit is False

    def test_initial_no_edit(self) -> None:
        """INITIAL state → no edit."""
        contact = _make_contact(name="Test")
        state = ContactState()
        _, flags = format_card_text(contact, state, phones=_make_phones())
        assert flags.show_edit is False


# --- build_card_keyboard edit button ---


class TestBuildCardKeyboardEdit:
    """Tests for ✏️ WebAppInfo button in keyboard."""

    def test_calling_answered_has_refresh_and_edit(self) -> None:
        """CALLING + answered → [🔄] [✏️] in same row."""
        flags = CardFlags(is_calling=True, show_back=False, show_edit=True)
        kb = build_card_keyboard(42, flags, webapp_url="https://example.com/webapp")
        rows = kb.inline_keyboard
        assert len(rows) == 1
        assert len(rows[0]) == 2
        assert rows[0][1].web_app is not None
        assert "contact_id=42" in rows[0][1].web_app.url

    def test_call_and_edit_same_row(self) -> None:
        """📞 + ✏️ in same row, ◀️ below."""
        flags = CardFlags(show_call=True, show_edit=True)
        kb = build_card_keyboard(42, flags, webapp_url="https://example.com/webapp")
        rows = kb.inline_keyboard
        assert len(rows[0]) == 2
        assert len(rows[1]) == 1

    def test_edit_alone_with_back(self) -> None:
        """✏️ alone + ◀️ (non-retryable disposition)."""
        flags = CardFlags(show_edit=True, show_call=False)
        kb = build_card_keyboard(42, flags, webapp_url="https://example.com/webapp")
        rows = kb.inline_keyboard
        assert len(rows) == 2
        assert rows[0][0].web_app is not None

    def test_no_edit_without_webapp_url(self) -> None:
        """show_edit=True but no webapp_url → no ✏️ button."""
        flags = CardFlags(show_edit=True)
        kb = build_card_keyboard(42, flags, webapp_url="")
        for row in kb.inline_keyboard:
            for btn in row:
                assert btn.web_app is None

    def test_no_edit_when_show_edit_false(self) -> None:
        """show_edit=False + webapp_url set → no ✏️ button."""
        flags = CardFlags(show_call=True, show_edit=False)
        kb = build_card_keyboard(
            42,
            flags,
            webapp_url="https://example.com/webapp",
        )
        for row in kb.inline_keyboard:
            for btn in row:
                assert btn.web_app is None

    def test_disposition_buttons_no_edit(self) -> None:
        """Disposition mode → no ✏️ even if show_edit."""
        flags = CardFlags(
            show_disposition=True,
            disposition_type="answer",
            show_edit=True,
        )
        kb = build_card_keyboard(42, flags, webapp_url="https://example.com/webapp")
        for row in kb.inline_keyboard:
            for btn in row:
                assert btn.web_app is None
