"""Tests for trainee feature templates."""

import pytest

from call_bot.features.trainee.templates import (
    AccessTemplates,
    BatchListTemplates,
    ContactCardTemplates,
    OnboardingTemplates,
)
from libs.i18n import _lang_var


class TestAccessTemplates:
    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_no_access(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = AccessTemplates.no_access()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_deactivated(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = AccessTemplates.deactivated()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_text_only(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = AccessTemplates.text_only()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0


class TestBatchListTemplates:
    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_batch_header(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = BatchListTemplates.batch_header(count=10, processed=3)
        finally:
            _lang_var.reset(token)
        assert "3" in result
        assert "10" in result

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_batch_empty(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = BatchListTemplates.batch_empty()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0


class TestContactCardTemplates:
    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_contact_card_minimal(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ContactCardTemplates.contact_card(
                name=None,
                city=None,
                age=None,
                height=None,
                weight=None,
                children_count=None,
                cesarean_count=None,
                blood_type=None,
            )
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_contact_card_full(self, lang: str) -> None:
        from datetime import UTC, datetime

        from call_bot.models.contact_phone import ContactPhone

        phones = [
            ContactPhone(
                id=1,
                contact_id=1,
                phone="+998901234567",
                is_primary=True,
                created_at=datetime(2026, 1, 1, tzinfo=UTC),
            ),
        ]
        token = _lang_var.set(lang)
        try:
            result = ContactCardTemplates.contact_card(
                name="Anna",
                city="Tashkent",
                age=28,
                height=165,
                weight=55,
                children_count=2,
                cesarean_count="1",
                blood_type="II+",
                phones=phones,
            )
        finally:
            _lang_var.reset(token)
        assert "+998901234567" in result
        assert "Anna" in result

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_call_initiated(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ContactCardTemplates.call_initiated()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_call_error_no_sip(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ContactCardTemplates.call_error_no_sip()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0


class TestOnboardingTemplates:
    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_step_contacts(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = OnboardingTemplates.step_contacts()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert "🔵" in result
        assert "🟢" in result
        assert "🔴" in result

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_step_calling(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = OnboardingTemplates.step_calling()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert "📞" in result
        assert "🔄" in result

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_step_disposition(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = OnboardingTemplates.step_disposition()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert "🟢" in result
        assert "🔔" in result

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_btn_next(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = OnboardingTemplates.btn_next()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert "→" in result


class TestStatusIcon:
    def test_none_returns_white_square(self) -> None:
        assert BatchListTemplates.status_icon(None) == "\u2b1c"

    def test_answer_returns_check(self) -> None:
        assert BatchListTemplates.status_icon("ANSWER") == "\u2705"

    def test_busy_returns_phone_off(self) -> None:
        assert BatchListTemplates.status_icon("BUSY") == "\U0001f4f5"

    def test_noanswer_returns_phone_off(self) -> None:
        assert BatchListTemplates.status_icon("NOANSWER") == "\U0001f4f5"

    def test_unknown_returns_phone_off(self) -> None:
        assert BatchListTemplates.status_icon("something_else") == "\U0001f4f5"


class TestCallResultTemplates:
    def test_call_result_reached_with_seconds(self) -> None:
        text = ContactCardTemplates.call_result_reached(seconds_talk=9)
        assert "9" in text

    def test_call_result_reached_zero_seconds(self) -> None:
        text = ContactCardTemplates.call_result_reached(seconds_talk=0)
        assert text  # non-empty

    def test_call_result_busy(self) -> None:
        text = ContactCardTemplates.call_result_busy()
        assert text  # non-empty

    def test_call_result_no_answer(self) -> None:
        text = ContactCardTemplates.call_result_no_answer()
        assert text  # non-empty

    def test_call_result_dropped(self) -> None:
        text = ContactCardTemplates.call_result_dropped()
        assert "💔" in text

    def test_call_result_text_fail_41_shows_dropped(self) -> None:
        """FAIL/41 should show dropped call text, not invalid number."""
        text = ContactCardTemplates.call_result_text(
            unitalk_state="FAIL",
            seconds_talk=0,
            cause=41,
        )
        assert "оборвался" in text or "uzildi" in text
        assert "Неверный" not in text

    def test_call_result_unknown(self) -> None:
        text = ContactCardTemplates.call_result_unknown()
        assert text  # non-empty

    def test_call_result_text_answer(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="ANSWER",
            seconds_talk=9,
            cause=16,
        )
        assert "9" in text

    def test_call_result_text_busy(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="BUSY",
            seconds_talk=0,
            cause=17,
        )
        assert text

    def test_call_result_nomoney(self) -> None:
        text = ContactCardTemplates.call_result_nomoney()
        assert text
        assert "🛑" in text

    def test_call_result_busyout_direct(self) -> None:
        text = ContactCardTemplates.call_result_busyout()
        assert "⚠️" in text
        assert "линии заняты" in text

    def test_call_result_text_nomoney(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="NOMONEY",
            seconds_talk=0,
            cause=16,
        )
        assert "🛑" in text

    def test_call_result_text_unknown(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="UNKNOWN",
            seconds_talk=0,
            cause=0,
        )
        assert "⚠️" in text

    def test_call_error_no_sip_updated(self) -> None:
        text = ContactCardTemplates.call_error_no_sip()
        assert "SIP" in text


class TestPhase25Templates:
    """New templates added in Phase 25."""

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_call_in_progress(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ContactCardTemplates.call_in_progress()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_contact_not_found(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ContactCardTemplates.contact_not_found()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_btn_understood(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = OnboardingTemplates.btn_understood()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0


class TestBtnNewBatch:
    def test_returns_string(self) -> None:
        result = BatchListTemplates.btn_new_batch()
        assert isinstance(result, str)
        assert len(result) > 0


class TestCallResultTextComposite:
    """call_result_text() with (state, cause) composite key."""

    def test_answer_16(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="ANSWER",
            seconds_talk=9,
            cause=16,
        )
        assert "✅" in text
        assert "9" in text

    def test_noanswer_16(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="NOANSWER",
            seconds_talk=0,
            cause=16,
        )
        assert "📵" in text
        assert "трубку" in text

    def test_noanswer_16_expanded_text(self) -> None:
        text = ContactCardTemplates.call_result_no_answer()
        assert "📵" in text
        assert "недоступен" in text

    def test_busy_17(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="BUSY",
            seconds_talk=0,
            cause=17,
        )
        assert "☎️" in text
        assert "Занято" in text

    def test_fail_41(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="FAIL",
            seconds_talk=0,
            cause=41,
        )
        assert "💔" in text
        assert "оборвался" in text
        assert "Неверный" not in text

    def test_fail_1(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="FAIL",
            seconds_talk=0,
            cause=1,
        )
        assert "❌" in text
        assert "не существует" in text

    def test_nomoney_16(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="NOMONEY",
            seconds_talk=0,
            cause=16,
        )
        assert "🛑" in text
        assert "баланс" in text

    def test_busyout_16(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="BUSYOUT",
            seconds_talk=0,
            cause=16,
        )
        assert "⚠️" in text
        assert "линии заняты" in text

    def test_unknown_combo_fallback(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="XYZZY",
            seconds_talk=0,
            cause=999,
        )
        assert "⚠️" in text
        assert "Неизвестная" in text


class TestIconChanges:
    def test_call_error_no_sip_uses_stop_icon(self) -> None:
        text = ContactCardTemplates.call_error_no_sip()
        assert "🛑" in text
        assert "⚠️" not in text

    def test_call_result_nomoney_uses_stop_icon(self) -> None:
        text = ContactCardTemplates.call_result_nomoney()
        assert "🛑" in text
        assert "⚠️" not in text

    def test_call_result_dead_number_uses_x_icon(self) -> None:
        text = ContactCardTemplates.call_result_dead_number()
        assert "❌" in text

    def test_call_result_busy_uses_muted_icon(self) -> None:
        text = ContactCardTemplates.call_result_busy()
        assert "☎️" in text


class TestRefreshTemplates:
    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_btn_refresh(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ContactCardTemplates.btn_refresh()
        finally:
            _lang_var.reset(token)
        assert "🔄" in result

    def test_refresh_too_early(self) -> None:
        text = ContactCardTemplates.refresh_too_early()
        assert "📞" in text

    def test_refresh_still_calling(self) -> None:
        text = ContactCardTemplates.refresh_still_calling()
        assert "📞" in text

    def test_refresh_api_error(self) -> None:
        text = ContactCardTemplates.refresh_api_error()
        assert "⚠️" in text
