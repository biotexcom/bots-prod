"""Phase S13 sub-scope D — bilingual banners for the 3 LLM failure categories.

Per design §8.1/§8.2:
- 🔴 transient: 429-min / 500 / 529 / Connection / Timeout post-3-retries
- 🚫 system: 401 / 403 / 404 / 429-day
- ⚠️ content: refusal / 413 RequestTooLarge / Pydantic ValidationError

Trainee sees the source surface (sub-card or main card) re-rendered with the
banner appended below the regular content. The trainee's text is NOT persisted
as draft — she re-enters via the same flow.
"""

from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class LLMErrorBannerTemplates:
    @staticmethod
    def transient() -> str:
        return _t(
            ru="🔴 Сервис временно перегружен, попробуй через минуту",
            uz=(
                "🔴 Xizmat vaqtincha ortiqcha yuklangan, "
                "bir daqiqadan keyin urinib ko'ring"
            ),
        )

    @staticmethod
    def system() -> str:
        return _t(
            ru="🚫 Ошибка системы, обратись к администратору",
            uz="🚫 Tizim xatosi — administratorga murojaat qiling",
        )

    @staticmethod
    def content() -> str:
        return _t(
            ru="⚠️ Не удалось обработать текст, переформулируй",
            uz="⚠️ Matnni qayta ishlash imkoni bo'lmadi, qayta yozing",
        )
