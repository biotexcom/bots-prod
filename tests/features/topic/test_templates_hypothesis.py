"""Property-based tests for topic templates."""

from hypothesis import given, settings

from call_bot.features.topic.templates import UploadTemplates
from tests.strategies import (
    error_messages,
    import_imported,
    import_skipped,
    import_totals,
)


class TestUploadTemplatesProperties:
    @given(total=import_totals, imported=import_imported, skipped=import_skipped)
    @settings(max_examples=50)
    def test_import_result_never_crashes(
        self, total: int, imported: int, skipped: int
    ) -> None:
        result = UploadTemplates.import_result(
            total=total, imported=imported, skipped=skipped
        )
        assert isinstance(result, str)
        assert len(result) > 0

    @given(error=error_messages)
    @settings(max_examples=50)
    def test_import_error_contains_error_text(self, error: str) -> None:
        result = UploadTemplates.import_error(error)
        assert error in result
