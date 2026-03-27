"""Tests for AddGirlTemplates."""

from datetime import date

from visa_bot.features.topic.templates.add_girl import AddGirlTemplates


class TestAddGirlTemplates:
    def test_ask_passport_photo(self) -> None:
        text = AddGirlTemplates.ask_passport_photo()
        assert "📸" in text
        assert "паспорт" in text.lower()

    def test_processing_photo(self) -> None:
        text = AddGirlTemplates.processing_photo()
        assert "⏳" in text

    def test_girl_added(self) -> None:
        text = AddGirlTemplates.girl_added(
            full_name="Мирзакаримова Дильноза Азадбековна",
            date_of_birth=date(1990, 7, 29),
            passport_number="FA9011248",
            valid_until=date(2034, 1, 16),
        )
        assert "✅" in text
        assert "Мирзакаримова Дильноза Азадбековна" in text
        assert "29 Июл 1990" in text
        assert "FA9011248" in text
        assert "16 Янв 2034" in text

    def test_ocr_error(self) -> None:
        text = AddGirlTemplates.ocr_error("Фото размыто")
        assert "❌" in text
        assert "Фото размыто" in text

    def test_service_unavailable(self) -> None:
        text = AddGirlTemplates.service_unavailable()
        assert "⚠️" in text

    def test_invalid_document(self) -> None:
        text = AddGirlTemplates.invalid_document()
        assert "фото" in text.lower() or "изображение" in text.lower()
