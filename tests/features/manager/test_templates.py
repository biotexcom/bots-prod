"""Tests for trainee feature templates."""

from unittest.mock import patch

import pytest

from call_bot.features.trainee.templates import ManagerTemplates


class TestManagerTemplates:
    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_no_access(self, lang: str) -> None:
        settings = type("S", (), {"bot_lang": lang})()
        with patch("call_bot.i18n.get_settings", return_value=settings):
            result = ManagerTemplates.no_access()
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_deactivated(self, lang: str) -> None:
        settings = type("S", (), {"bot_lang": lang})()
        with patch("call_bot.i18n.get_settings", return_value=settings):
            result = ManagerTemplates.deactivated()
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_text_only(self, lang: str) -> None:
        settings = type("S", (), {"bot_lang": lang})()
        with patch("call_bot.i18n.get_settings", return_value=settings):
            result = ManagerTemplates.text_only()
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_batch_header(self, lang: str) -> None:
        settings = type("S", (), {"bot_lang": lang})()
        with patch("call_bot.i18n.get_settings", return_value=settings):
            result = ManagerTemplates.batch_header(count=10, processed=3)
        assert "3" in result
        assert "10" in result

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_batch_empty(self, lang: str) -> None:
        settings = type("S", (), {"bot_lang": lang})()
        with patch("call_bot.i18n.get_settings", return_value=settings):
            result = ManagerTemplates.batch_empty()
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_contact_card_minimal(self, lang: str) -> None:
        settings = type("S", (), {"bot_lang": lang})()
        with patch("call_bot.i18n.get_settings", return_value=settings):
            result = ManagerTemplates.contact_card(
                phone="+998901234567",
                name=None,
                city=None,
                age=None,
                height=None,
                weight=None,
                children_count=None,
                cesarean_count=None,
                blood_type=None,
            )
        assert "+998901234567" in result

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_contact_card_full(self, lang: str) -> None:
        settings = type("S", (), {"bot_lang": lang})()
        with patch("call_bot.i18n.get_settings", return_value=settings):
            result = ManagerTemplates.contact_card(
                phone="+998901234567",
                name="Anna",
                city="Tashkent",
                age=28,
                height=165,
                weight=55,
                children_count=2,
                cesarean_count="1",
                blood_type="II+",
            )
        assert "+998901234567" in result
        assert "Anna" in result

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_call_initiated(self, lang: str) -> None:
        settings = type("S", (), {"bot_lang": lang})()
        with patch("call_bot.i18n.get_settings", return_value=settings):
            result = ManagerTemplates.call_initiated()
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_call_error_no_sip(self, lang: str) -> None:
        settings = type("S", (), {"bot_lang": lang})()
        with patch("call_bot.i18n.get_settings", return_value=settings):
            result = ManagerTemplates.call_error_no_sip()
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_help_instruction(self, lang: str) -> None:
        settings = type("S", (), {"bot_lang": lang})()
        with patch("call_bot.i18n.get_settings", return_value=settings):
            result = ManagerTemplates.help_instruction()
        assert isinstance(result, str)
        assert "/start" in result


class TestStatusIcon:
    def test_none_returns_white_square(self) -> None:
        assert ManagerTemplates.status_icon(None) == "⬜"

    def test_answer_returns_check(self) -> None:
        assert ManagerTemplates.status_icon("ANSWER") == "✅"

    def test_busy_retry_0_returns_retry(self) -> None:
        assert ManagerTemplates.status_icon("BUSY", retry_count=0) == "\U0001f504"

    def test_noanswer_retry_0_returns_retry(self) -> None:
        assert ManagerTemplates.status_icon("NOANSWER", retry_count=0) == "\U0001f504"

    def test_unknown_returns_phone_off(self) -> None:
        assert ManagerTemplates.status_icon("something_else") == "\U0001f4f5"


class TestCallResultTemplates:
    def test_call_result_reached_with_seconds(self) -> None:
        text = ManagerTemplates.call_result_reached(seconds_talk=9)
        assert "9" in text

    def test_call_result_reached_zero_seconds(self) -> None:
        text = ManagerTemplates.call_result_reached(seconds_talk=0)
        assert text  # non-empty

    def test_call_result_busy(self) -> None:
        text = ManagerTemplates.call_result_busy()
        assert text  # non-empty

    def test_call_result_no_answer(self) -> None:
        text = ManagerTemplates.call_result_no_answer()
        assert text  # non-empty

    def test_call_result_fail(self) -> None:
        text = ManagerTemplates.call_result_fail()
        assert text  # non-empty

    def test_call_result_unknown(self) -> None:
        text = ManagerTemplates.call_result_unknown()
        assert text  # non-empty

    def test_call_result_text_answer(self) -> None:
        text = ManagerTemplates.call_result_text(unitalk_state="ANSWER", seconds_talk=9)
        assert "9" in text

    def test_call_result_text_busy(self) -> None:
        text = ManagerTemplates.call_result_text(unitalk_state="BUSY", seconds_talk=0)
        assert text


class TestPhase25Templates:
    """New templates added in Phase 25."""

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_start_blocked(self, lang: str) -> None:
        settings = type("S", (), {"bot_lang": lang})()
        with patch("call_bot.i18n.get_settings", return_value=settings):
            result = ManagerTemplates.start_blocked()
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_call_in_progress(self, lang: str) -> None:
        settings = type("S", (), {"bot_lang": lang})()
        with patch("call_bot.i18n.get_settings", return_value=settings):
            result = ManagerTemplates.call_in_progress()
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_contact_not_found(self, lang: str) -> None:
        settings = type("S", (), {"bot_lang": lang})()
        with patch("call_bot.i18n.get_settings", return_value=settings):
            result = ManagerTemplates.contact_not_found()
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_btn_understood(self, lang: str) -> None:
        settings = type("S", (), {"bot_lang": lang})()
        with patch("call_bot.i18n.get_settings", return_value=settings):
            result = ManagerTemplates.btn_understood()
        assert isinstance(result, str)
        assert len(result) > 0


class TestBtnNewBatch:
    def test_returns_string(self) -> None:
        result = ManagerTemplates.btn_new_batch()
        assert isinstance(result, str)
        assert len(result) > 0
