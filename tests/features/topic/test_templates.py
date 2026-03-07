"""Tests for topic templates (split into per-handler classes)."""

import dataclasses

from call_bot.features.topic.templates import (
    ClearTemplates,
    GetEmailTemplates,
    GetIdTemplates,
    GetPassportTemplates,
    GetPseudonymTemplates,
    MenuTemplates,
    TraineeListTemplates,
    UploadTemplates,
)


class TestMenuTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(MenuTemplates)
        assert MenuTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]

    def test_menu_header(self) -> None:
        assert isinstance(MenuTemplates.menu_header(), str)

    def test_no_access(self) -> None:
        assert isinstance(MenuTemplates.no_access(), str)

    def test_use_menu_buttons(self) -> None:
        assert isinstance(MenuTemplates.use_menu_buttons(), str)

    def test_btn_upload(self) -> None:
        assert len(MenuTemplates.btn_upload()) > 0

    def test_btn_clear(self) -> None:
        assert len(MenuTemplates.btn_clear()) > 0

    def test_btn_add_manager(self) -> None:
        assert len(MenuTemplates.btn_add_manager()) > 0

    def test_btn_managers(self) -> None:
        assert len(MenuTemplates.btn_managers()) > 0


class TestUploadTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(UploadTemplates)

    def test_request_csv_file(self) -> None:
        assert "CSV" in UploadTemplates.request_csv_file().upper()

    def test_import_result(self) -> None:
        result = UploadTemplates.import_result(total=50, imported=45, skipped=5)
        assert "50" in result
        assert "45" in result

    def test_import_error(self) -> None:
        assert "bad phone" in UploadTemplates.import_error("bad phone")

    def test_invalid_file(self) -> None:
        assert "csv" in UploadTemplates.invalid_file().lower()

    def test_processing(self) -> None:
        assert isinstance(UploadTemplates.processing(), str)

    def test_send_csv_file(self) -> None:
        assert isinstance(UploadTemplates.send_csv_file(), str)


class TestClearTemplates:
    def test_cleared(self) -> None:
        assert isinstance(ClearTemplates.cleared(), str)


class TestGetIdTemplates:
    def test_enter_manager_id(self) -> None:
        assert isinstance(GetIdTemplates.enter_manager_id(), str)

    def test_invalid_manager_id(self) -> None:
        assert isinstance(GetIdTemplates.invalid_manager_id(), str)

    def test_send_text(self) -> None:
        assert isinstance(GetIdTemplates.send_text(), str)


class TestGetPassportTemplates:
    def test_ask_passport_photo(self) -> None:
        assert isinstance(GetPassportTemplates.ask_passport_photo(), str)

    def test_processing_photo(self) -> None:
        assert isinstance(GetPassportTemplates.processing_photo(), str)

    def test_passport_result(self) -> None:
        result = GetPassportTemplates.passport_result(name="Ivanov Ivan")
        assert "Ivanov Ivan" in result

    def test_invalid_document_type(self) -> None:
        assert isinstance(GetPassportTemplates.invalid_document_type(), str)

    def test_send_photo(self) -> None:
        assert isinstance(GetPassportTemplates.send_photo(), str)


class TestGetPseudonymTemplates:
    def test_ask_pseudonym(self) -> None:
        assert isinstance(GetPseudonymTemplates.ask_pseudonym(), str)

    def test_invalid_pseudonym(self) -> None:
        assert isinstance(GetPseudonymTemplates.invalid_pseudonym(), str)

    def test_send_text(self) -> None:
        assert isinstance(GetPseudonymTemplates.send_text(), str)


class TestGetEmailTemplates:
    def test_ask_email(self) -> None:
        assert isinstance(GetEmailTemplates.ask_email(), str)

    def test_invalid_email(self) -> None:
        assert isinstance(GetEmailTemplates.invalid_email(), str)

    def test_trainee_saved(self) -> None:
        assert isinstance(GetEmailTemplates.trainee_saved(), str)

    def test_send_text(self) -> None:
        assert isinstance(GetEmailTemplates.send_text(), str)


class TestTraineeListTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(TraineeListTemplates)

    def test_manager_not_found(self) -> None:
        assert isinstance(TraineeListTemplates.manager_not_found(), str)

    def test_manager_deactivated(self) -> None:
        assert isinstance(TraineeListTemplates.manager_deactivated(), str)

    def test_manager_activated(self) -> None:
        assert isinstance(TraineeListTemplates.manager_activated(), str)

    def test_btn_deactivate(self) -> None:
        assert isinstance(TraineeListTemplates.btn_deactivate(), str)

    def test_btn_activate(self) -> None:
        assert isinstance(TraineeListTemplates.btn_activate(), str)

    def test_btn_back_to_list(self) -> None:
        assert isinstance(TraineeListTemplates.btn_back_to_list(), str)

    def test_manager_list_empty(self) -> None:
        assert isinstance(TraineeListTemplates.manager_list_empty(), str)


class TestFormatName:
    def test_full_name_three_parts(self) -> None:
        result = TraineeListTemplates.format_name(
            name="Камила", real_name="Иванова Анна Петровна"
        )
        assert result == "Иванова А.П."

    def test_full_name_two_parts(self) -> None:
        result = TraineeListTemplates.format_name(
            name="Камила", real_name="Петрова Мария"
        )
        assert result == "Петрова М."

    def test_real_name_none_uses_name(self) -> None:
        result = TraineeListTemplates.format_name(name="Камила", real_name=None)
        assert result == "Камила"

    def test_real_name_empty_uses_name(self) -> None:
        result = TraineeListTemplates.format_name(name="Камила", real_name="")
        assert result == "Камила"

    def test_single_word_real_name(self) -> None:
        result = TraineeListTemplates.format_name(name="X", real_name="Иванова")
        assert result == "Иванова"


class TestManagerListHeader:
    def test_single_page(self) -> None:
        result = TraineeListTemplates.manager_list_header(page=1, total_pages=1)
        # Should not contain page numbers when single page
        assert "/" not in result

    def test_multi_page(self) -> None:
        result = TraineeListTemplates.manager_list_header(page=2, total_pages=3)
        assert "2" in result
        assert "3" in result


class TestManagerListItem:
    def test_active(self) -> None:
        result = TraineeListTemplates.manager_list_item(
            index=1, display_name="Иванова А.П.", is_active=True
        )
        assert "✅" in result
        assert "Иванова А.П." in result

    def test_inactive(self) -> None:
        result = TraineeListTemplates.manager_list_item(
            index=2, display_name="Петрова М.", is_active=False
        )
        assert "❌" in result


class TestManagerCard:
    def test_active(self) -> None:
        result = TraineeListTemplates.manager_card(
            display_name="Иванова А.П.",
            telegram_id=123456,
            role="trainee",
            is_active=True,
        )
        assert "Иванова А.П." in result
        assert "123456" in result

    def test_inactive(self) -> None:
        result = TraineeListTemplates.manager_card(
            display_name="Петрова М.",
            telegram_id=789,
            role="owner",
            is_active=False,
        )
        assert "789" in result
