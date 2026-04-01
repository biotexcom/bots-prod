"""Tests for onboarding template text quality."""

from call_bot.features.trainee.templates import OnboardingTemplates


class TestStepContacts:
    def test_header_is_html_bold(self) -> None:
        text = OnboardingTemplates.step_contacts()
        assert "<b>" in text
        assert "</b>" in text
        assert "<b>━━ 📋 Список контактов ━━</b>" in text

    def test_buttons_in_guillemets(self) -> None:
        text = OnboardingTemplates.step_contacts()
        assert "«🔄 Новый список»" in text


class TestStepCalling:
    def test_header_is_html_bold(self) -> None:
        text = OnboardingTemplates.step_calling()
        assert "<b>━━ 📞 Как звонить ━━</b>" in text

    def test_results_match_card(self) -> None:
        text = OnboardingTemplates.step_calling()
        assert "✅ — Дозвонилась" in text
        assert "📵 — Не берёт трубку или недоступен" in text
        assert "☎️ — Занято" in text
        assert "❌ — Неверный номер" in text
        assert "🛑 — Пополните баланс" in text
        assert "⚠️ — Все линии заняты" in text

    def test_no_phone_off_icon(self) -> None:
        text = OnboardingTemplates.step_calling()
        assert "📴" not in text

    def test_buttons_in_guillemets(self) -> None:
        text = OnboardingTemplates.step_calling()
        assert "«📞 Позвонить»" in text
        assert "«🔄 Обновить»" in text
        assert "«◀️ К списку»" in text


class TestStepDisposition:
    def test_header_is_html_bold(self) -> None:
        text = OnboardingTemplates.step_disposition()
        assert "<b>━━ 🎧 После звонка ━━</b>" in text

    def test_links_to_card_results(self) -> None:
        text = OnboardingTemplates.step_disposition()
        assert "✅" in text
        assert "📵" in text
