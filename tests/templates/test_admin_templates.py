"""Tests for admin message templates."""

from call_bot.templates.messages import AdminTemplates


class TestAdminTemplates:
    def test_frozen_dataclass(self) -> None:
        t = AdminTemplates()
        assert hasattr(t, "__dataclass_fields__")

    def test_request_csv_file(self) -> None:
        text = AdminTemplates.request_csv_file()
        assert isinstance(text, str)
        assert "CSV" in text

    def test_import_result_all_imported(self) -> None:
        text = AdminTemplates.import_result(
            total=50,
            imported=50,
            skipped=0,
            errors=[],
        )
        assert "50" in text

    def test_import_result_with_skipped(self) -> None:
        text = AdminTemplates.import_result(
            total=50,
            imported=45,
            skipped=5,
            errors=[],
        )
        assert "45" in text
        assert "5" in text

    def test_import_result_with_errors(self) -> None:
        text = AdminTemplates.import_result(
            total=50,
            imported=40,
            skipped=5,
            errors=["Row 3: empty phone", "Row 7: empty phone"],
        )
        assert "40" in text
        assert "2" in text

    def test_import_error(self) -> None:
        text = AdminTemplates.import_error("CSV must contain a 'phone' column")
        assert "phone" in text
        assert isinstance(text, str)

    def test_invalid_file(self) -> None:
        text = AdminTemplates.invalid_file()
        assert isinstance(text, str)
        assert "CSV" in text or "csv" in text
