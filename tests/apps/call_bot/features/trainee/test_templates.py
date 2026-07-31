"""Tests for trainee feature templates."""

import pytest

from apps.call_bot.features.trainee.templates import (
    BatchListTemplates,
    ContactCardTemplates,
)
from libs.core.i18n import _lang_var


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

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_phone_call_in_progress(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = BatchListTemplates.phone_call_in_progress("Nigora")
        finally:
            _lang_var.reset(token)
        assert "Nigora" in result
        if lang == "ru":
            assert "Ей сейчас звонит" in result
        else:
            assert "qo'ng'iroq qilyapti" in result

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_phone_in_program(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = BatchListTemplates.phone_in_program()
        finally:
            _lang_var.reset(token)
        if lang == "ru":
            assert result == "✅ Она уже в программе"
        else:
            assert result == "✅ U allaqachon dasturda"

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_phone_own(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = BatchListTemplates.phone_own()
        finally:
            _lang_var.reset(token)
        if lang == "ru":
            assert "уже в твоём" in result
        else:
            assert "allaqachon" in result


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

        from apps.call_bot.models.contact_phone import ContactPhone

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
                cesarean_count=1,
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

    def test_wrong_phone_trashed_ru_uz_differ(self) -> None:
        token = _lang_var.set("ru")
        try:
            ru = ContactCardTemplates.wrong_phone_trashed()
        finally:
            _lang_var.reset(token)
        token = _lang_var.set("uz")
        try:
            uz = ContactCardTemplates.wrong_phone_trashed()
        finally:
            _lang_var.reset(token)
        assert ru and uz and ru != uz

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_call_error_no_sip(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = ContactCardTemplates.call_error_no_sip()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_call_error_sip_busy_ru(self) -> None:
        token = _lang_var.set("ru")
        try:
            text = ContactCardTemplates.call_error_sip_busy()
        finally:
            _lang_var.reset(token)
        assert text == (
            "🛑 Линия не в сети — проверьте, что в софтфоне выбрана ваша "
            "линия и стоит статус «В сети»"
        )

    def test_call_error_sip_busy_uz(self) -> None:
        token = _lang_var.set("uz")
        try:
            text = ContactCardTemplates.call_error_sip_busy()
        finally:
            _lang_var.reset(token)
        assert text == (
            "🛑 Liniya tarmoqda yo'q — softfonda o'z liniyangiz tanlangani "
            "va «Tarmoqda» holati turganini tekshiring"
        )


class TestCallResultTemplates:
    def test_call_result_reached_with_seconds(self) -> None:
        text = ContactCardTemplates.call_result_reached(seconds_talk=9)
        assert "9" in text

    def test_call_result_reached_zero_seconds(self) -> None:
        text = ContactCardTemplates.call_result_reached(seconds_talk=0)
        assert text  # non-empty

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


class TestStateAwareResultText:
    """obzvon-1 §4.1: unlisted not-reached combos → «Не дозвонилась», not unknown."""

    @pytest.mark.parametrize(
        ("state", "cause"),
        [
            ("NOANSWER", 16),
            ("NOANSWER", None),
            ("BUSY", 17),
            ("FAIL", 41),
            ("FAIL", 99),
            ("FAIL", None),
        ],
    )
    def test_not_reached_states_show_not_reached(
        self, state: str, cause: int | None
    ) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state=state, seconds_talk=0, cause=cause
        )
        assert "📞" in text
        assert "Не дозвонилась" in text

    def test_fail_1_still_dead_number(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="FAIL", seconds_talk=0, cause=1
        )
        assert "❌" in text
        assert "не существует" in text

    def test_answer_off_cause_still_reached(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="ANSWER", seconds_talk=7, cause=31
        )
        assert "✅" in text
        assert "7" in text

    def test_unknown_state_still_unknown(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="XYZZY", seconds_talk=0, cause=999
        )
        assert "Неизвестная" in text

    def test_not_reached_uz_branch(self) -> None:
        token = _lang_var.set("uz")
        try:
            text = ContactCardTemplates.call_result_not_reached()
        finally:
            _lang_var.reset(token)
        assert text == "📞 Bog'lana olmadi"


class TestBoldStateHeaders:
    """obzvon-1 §4.4: bold header above the buttons (HTML card)."""

    def test_header_not_reached_ru(self) -> None:
        text = ContactCardTemplates.header_not_reached()
        assert text == "<b>📞 Не дозвонилась — выберите причину</b>"

    def test_header_not_reached_uz(self) -> None:
        token = _lang_var.set("uz")
        try:
            text = ContactCardTemplates.header_not_reached()
        finally:
            _lang_var.reset(token)
        assert text == "<b>📞 Bog'lana olmadi — sababni tanlang</b>"

    def test_header_answered_ru(self) -> None:
        assert (
            ContactCardTemplates.header_answered(143)
            == "<b>✅ Дозвонилась (143 сек)</b>"
        )

    def test_header_answered_uz(self) -> None:
        token = _lang_var.set("uz")
        try:
            text = ContactCardTemplates.header_answered(143)
        finally:
            _lang_var.reset(token)
        assert text == "<b>✅ Javob berdi (143 sek)</b>"
