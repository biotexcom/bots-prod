"""Content filter middleware templates (shared across features)."""

from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class ContentFilterTemplates:
    """Texts for `libs/middleware/dialog/content_filter.py::ContentFilterMiddleware`.

    `use_menu_buttons` is the soft default when the trainee sends a message
    outside any FSM state that expects one. `send_text` is the per-rule reply
    when an FSM state expects `frozenset({"text"})` and a non-text arrives.
    """

    @staticmethod
    def use_menu_buttons() -> str:
        return _t(
            ru="👆 Используйте кнопки меню",
            uz="👆 Menyu tugmalaridan foydalaning",
        )

    @staticmethod
    def send_text() -> str:
        return _t(
            ru="✍️ Отправь текстом, пожалуйста",
            uz="✍️ Iltimos, matn yuboring",
        )

    @staticmethod
    def send_text_formal() -> str:
        """Polite вы-form variant for PUBLIC text steps (ad intake)."""
        return _t(
            ru="✍️ Отправьте, пожалуйста, текстом",
            uz="✍️ Iltimos, matn ko'rinishida yuboring",
        )

    @staticmethod
    def translation_in_progress() -> str:
        return _t(
            ru="❗Дождитесь ответа модели",
            uz="❗Model javobini kuting",
        )
