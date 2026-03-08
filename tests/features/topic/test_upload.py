"""Tests for upload templates and file size validation."""

from call_bot.features.topic.templates import UploadTemplates


class TestUploadTemplates:
    def test_file_too_large_ru(self) -> None:
        text = UploadTemplates.file_too_large()
        assert "1 МБ" in text or "1 MB" in text

    def test_file_too_large_is_string(self) -> None:
        assert isinstance(UploadTemplates.file_too_large(), str)
