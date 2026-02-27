"""Property-based tests for AdminTemplates."""

from hypothesis import given, settings
from hypothesis import strategies as st

from call_bot.templates.messages import AdminTemplates
from tests.strategies import totals


class TestAdminTemplatesProperties:
    @given(total=totals, imported=totals, skipped=totals)
    @settings(max_examples=50)
    def test_import_result_never_crashes(
        self,
        total: int,
        imported: int,
        skipped: int,
    ) -> None:
        """import_result returns str for any valid inputs."""
        result = AdminTemplates.import_result(
            total=total,
            imported=imported,
            skipped=skipped,
        )
        assert isinstance(result, str)

    @given(total=totals, imported=totals, skipped=totals)
    @settings(max_examples=50)
    def test_import_result_contains_imported_count(
        self,
        total: int,
        imported: int,
        skipped: int,
    ) -> None:
        """import_result always shows imported count."""
        result = AdminTemplates.import_result(
            total=total,
            imported=imported,
            skipped=skipped,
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
            total=total,
            imported=imported,
            skipped=0,
        )
        result_nonzero = AdminTemplates.import_result(
            total=total,
            imported=imported,
            skipped=5,
        )
        assert "Уже в базе" not in result_zero
        assert "Уже в базе" in result_nonzero

    @given(message=st.text(min_size=1, max_size=200))
    @settings(max_examples=50)
    def test_import_error_contains_message(self, message: str) -> None:
        """import_error always includes the error message."""
        result = AdminTemplates.import_error(message)
        assert message in result
