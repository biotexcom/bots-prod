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
