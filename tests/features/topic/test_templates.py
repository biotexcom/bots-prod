"""Tests for topic templates."""

import dataclasses

from call_bot.features.topic.templates import TopicTemplates


class TestTopicTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(TopicTemplates)
        assert TopicTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]

    def test_menu_header(self) -> None:
        result = TopicTemplates.menu_header()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_request_csv_file(self) -> None:
        result = TopicTemplates.request_csv_file()
        assert isinstance(result, str)
        assert "CSV" in result

    def test_import_result(self) -> None:
        result = TopicTemplates.import_result(total=50, imported=45, skipped=5)
        assert "50" in result
        assert "45" in result

    def test_import_error(self) -> None:
        result = TopicTemplates.import_error("bad phone")
        assert "bad phone" in result

    def test_invalid_file(self) -> None:
        result = TopicTemplates.invalid_file()
        assert "csv" in result.lower()

    def test_processing(self) -> None:
        result = TopicTemplates.processing()
        assert isinstance(result, str)

    def test_cleared(self) -> None:
        result = TopicTemplates.cleared()
        assert isinstance(result, str)

    def test_no_access(self) -> None:
        result = TopicTemplates.no_access()
        assert isinstance(result, str)

    def test_enter_manager_id(self) -> None:
        result = TopicTemplates.enter_manager_id()
        assert isinstance(result, str)

    def test_manager_not_found(self) -> None:
        result = TopicTemplates.manager_not_found()
        assert isinstance(result, str)

    def test_manager_link(self) -> None:
        result = TopicTemplates.manager_link(bot_username="testbot")
        assert "testbot" in result

    def test_invalid_manager_id(self) -> None:
        result = TopicTemplates.invalid_manager_id()
        assert isinstance(result, str)

    def test_btn_upload(self) -> None:
        result = TopicTemplates.btn_upload()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_btn_clear(self) -> None:
        result = TopicTemplates.btn_clear()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_btn_add_manager(self) -> None:
        result = TopicTemplates.btn_add_manager()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_btn_managers(self) -> None:
        result = TopicTemplates.btn_managers()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_btn_deactivate(self) -> None:
        result = TopicTemplates.btn_deactivate()
        assert isinstance(result, str)

    def test_btn_activate(self) -> None:
        result = TopicTemplates.btn_activate()
        assert isinstance(result, str)

    def test_btn_back_to_list(self) -> None:
        result = TopicTemplates.btn_back_to_list()
        assert isinstance(result, str)

    def test_manager_deactivated(self) -> None:
        result = TopicTemplates.manager_deactivated()
        assert isinstance(result, str)

    def test_manager_activated(self) -> None:
        result = TopicTemplates.manager_activated()
        assert isinstance(result, str)

    def test_manager_list_empty(self) -> None:
        result = TopicTemplates.manager_list_empty()
        assert isinstance(result, str)


class TestFormatName:
    def test_full_name_three_parts(self) -> None:
        result = TopicTemplates.format_name(
            name="Камила", real_name="Иванова Анна Петровна"
        )
        assert result == "Иванова А.П."

    def test_full_name_two_parts(self) -> None:
        result = TopicTemplates.format_name(name="Камила", real_name="Петрова Мария")
        assert result == "Петрова М."

    def test_real_name_none_uses_name(self) -> None:
        result = TopicTemplates.format_name(name="Камила", real_name=None)
        assert result == "Камила"

    def test_real_name_empty_uses_name(self) -> None:
        result = TopicTemplates.format_name(name="Камила", real_name="")
        assert result == "Камила"

    def test_single_word_real_name(self) -> None:
        result = TopicTemplates.format_name(name="X", real_name="Иванова")
        assert result == "Иванова"


class TestManagerListHeader:
    def test_single_page(self) -> None:
        result = TopicTemplates.manager_list_header(page=1, total_pages=1)
        assert "стр" not in result.lower()

    def test_multi_page(self) -> None:
        result = TopicTemplates.manager_list_header(page=2, total_pages=3)
        assert "2" in result
        assert "3" in result


class TestManagerListItem:
    def test_active_with_sip(self) -> None:
        result = TopicTemplates.manager_list_item(
            index=1, display_name="Иванова А.П.", is_active=True, sip_line="10001"
        )
        assert "✅" in result
        assert "Иванова А.П." in result
        assert "10001" in result

    def test_inactive_no_sip(self) -> None:
        result = TopicTemplates.manager_list_item(
            index=2, display_name="Петрова М.", is_active=False, sip_line=None
        )
        assert "❌" in result
        assert "SIP" not in result


class TestManagerCard:
    def test_active_with_sip(self) -> None:
        result = TopicTemplates.manager_card(
            display_name="Иванова А.П.",
            telegram_id=123456,
            role="trainee",
            sip_line="10001",
            is_active=True,
        )
        assert "Иванова А.П." in result
        assert "123456" in result
        assert "10001" in result
        assert "Активна" in result

    def test_inactive_no_sip(self) -> None:
        result = TopicTemplates.manager_card(
            display_name="Петрова М.",
            telegram_id=789,
            role="owner",
            sip_line=None,
            is_active=False,
        )
        assert "Неактивна" in result
        assert "—" in result
