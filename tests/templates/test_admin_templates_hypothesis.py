"""Property-based tests for AdminTemplates."""

from hypothesis import given, settings
from hypothesis import strategies as st

from call_bot.templates.messages import AdminTemplates
from tests.strategies import import_errors, totals


class TestAdminTemplatesProperties:
    @given(total=totals, imported=totals, skipped=totals, errors=import_errors)
    @settings(max_examples=50)
    def test_import_result_never_crashes(
        self,
        total: int,
        imported: int,
        skipped: int,
        errors: list[str],
    ) -> None:
        """import_result returns str for any valid inputs."""
        result = AdminTemplates.import_result(
            total=total,
            imported=imported,
            skipped=skipped,
            errors=errors,
        )
        assert isinstance(result, str)

    @given(total=totals, imported=totals, skipped=totals, errors=import_errors)
    @settings(max_examples=50)
    def test_import_result_contains_imported_count(
        self,
        total: int,
        imported: int,
        skipped: int,
        errors: list[str],
    ) -> None:
        """import_result always shows imported count."""
        result = AdminTemplates.import_result(
            total=total,
            imported=imported,
            skipped=skipped,
            errors=errors,
        )
        assert str(imported) in result

    @given(total=totals, imported=totals)
    @settings(max_examples=50)
    def test_import_result_skipped_shown_iff_nonzero(
        self,
        total: int,
        imported: int,
    ) -> None:
        """Skipped line appears only when skipped > 0."""
        result_zero = AdminTemplates.import_result(
            total=total, imported=imported, skipped=0, errors=[],
        )
        result_nonzero = AdminTemplates.import_result(
            total=total, imported=imported, skipped=5, errors=[],
        )
        assert "дубликатов" not in result_zero
        assert "дубликатов" in result_nonzero

    @given(total=totals, imported=totals)
    @settings(max_examples=50)
    def test_import_result_errors_shown_iff_nonempty(
        self,
        total: int,
        imported: int,
    ) -> None:
        """Error count line appears only when errors list is non-empty."""
        result_empty = AdminTemplates.import_result(
            total=total, imported=imported, skipped=0, errors=[],
        )
        result_with = AdminTemplates.import_result(
            total=total, imported=imported, skipped=0, errors=["err1"],
        )
        assert "Ошибок" not in result_empty
        assert "Ошибок" in result_with

    @given(message=st.text(min_size=1, max_size=200))
    @settings(max_examples=50)
    def test_import_error_contains_message(self, message: str) -> None:
        """import_error always includes the error message."""
        result = AdminTemplates.import_error(message)
        assert message in result
