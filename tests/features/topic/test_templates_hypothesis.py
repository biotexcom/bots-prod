"""Property-based tests for TopicTemplates."""

from hypothesis import given, settings

from call_bot.features.topic.templates import TopicTemplates
from tests.strategies import (
    bot_usernames,
    error_messages,
    import_imported,
    import_skipped,
    import_totals,
)


class TestTopicTemplatesProperties:
    @given(total=import_totals, imported=import_imported, skipped=import_skipped)
    @settings(max_examples=50)
    def test_import_result_never_crashes(
        self, total: int, imported: int, skipped: int
    ) -> None:
        result = TopicTemplates.import_result(
            total=total, imported=imported, skipped=skipped
        )
        assert isinstance(result, str)
        assert len(result) > 0

    @given(error=error_messages)
    @settings(max_examples=50)
    def test_import_error_contains_error_text(self, error: str) -> None:
        result = TopicTemplates.import_error(error)
        assert error in result

    @given(username=bot_usernames)
    @settings(max_examples=50)
    def test_manager_link_contains_username(self, username: str) -> None:
        result = TopicTemplates.manager_link(bot_username=username)
        assert username in result
