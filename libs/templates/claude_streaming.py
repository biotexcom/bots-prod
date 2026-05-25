"""Shared Claude streaming templates — errors, status, truncation."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class ClaudeStreamingTemplates:
    @staticmethod
    def error_server() -> str:
        return _t(
            ru="⚠️ Сервер временно недоступен.\nПопробуйте через пару минут.",
            uz=(
                "⚠️ Server vaqtincha ishlamayapti.\n"
                "Bir necha daqiqadan keyin urinib ko'ring."
            ),
        )

    @staticmethod
    def error_timeout() -> str:
        return _t(
            ru="⚠️ Claude не ответил.\nПопробуйте ещё раз.",
            uz="⚠️ Claude javob bermadi.\nQaytadan urinib ko'ring.",
        )

    @staticmethod
    def error_limit() -> str:
        return _t(
            ru="⚠️ Лимит запросов исчерпан.\nПопробуйте через 15 минут.",
            uz="⚠️ So'rovlar limiti tugadi.\n15 daqiqadan keyin urinib ko'ring.",
        )

    @staticmethod
    def classify_error(error_text: str) -> str:
        if "timeout" in error_text:
            return ClaudeStreamingTemplates.error_timeout()
        if "limit" in error_text.lower():
            return ClaudeStreamingTemplates.error_limit()
        return ClaudeStreamingTemplates.error_server()

    @staticmethod
    def thinking_prefix() -> str:
        return "🤔 "

    @staticmethod
    def retry_message(attempt_info: str) -> str:
        return _t(
            ru=f"⏳ Повторная попытка ({attempt_info}), подождите...",
            uz=f"⏳ Qayta urinish ({attempt_info}), kuting...",
        )

    @staticmethod
    def compacting_message() -> str:
        return _t(
            ru="🔄 Контекст сжимается, подождите...",
            uz="🔄 Kontekst siqilmoqda, kuting...",
        )

    @staticmethod
    def truncated_suffix() -> str:
        return _t(
            ru="\n\n⚠️ Ответ обрезан. Задайте более конкретный вопрос.",
            uz="\n\n⚠️ Javob qisqartirildi. Aniqroq savol bering.",
        )
