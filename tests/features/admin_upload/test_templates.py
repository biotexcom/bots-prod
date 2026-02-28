"""Tests for admin upload templates."""

import dataclasses

from call_bot.features.admin_upload.templates import AdminUploadTemplates


class TestAdminUploadTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(AdminUploadTemplates)
        assert AdminUploadTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]

    def test_request_csv_file(self) -> None:
        result = AdminUploadTemplates.request_csv_file()
        assert isinstance(result, str)
        assert "CSV" in result or "csv" in result.lower()

    def test_import_result(self) -> None:
        result = AdminUploadTemplates.import_result(total=100, imported=80, skipped=20)
        assert "80" in result
        assert "100" in result

    def test_import_result_no_skipped(self) -> None:
        result = AdminUploadTemplates.import_result(total=50, imported=50, skipped=0)
        assert "50" in result
        assert "Уже в базе" not in result

    def test_import_error(self) -> None:
        result = AdminUploadTemplates.import_error("bad format")
        assert "bad format" in result

    def test_invalid_file(self) -> None:
        result = AdminUploadTemplates.invalid_file()
        assert ".csv" in result
