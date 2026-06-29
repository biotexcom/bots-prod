"""Bilingual texts for the topic-group surfaces — `TopicGroupGuard` and the
`TopicService` rebuild (design §3.12). RU/UZ pairs are the canonical source; the
lab surface is UZ."""

from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class TopicGroupTemplates:
    @staticmethod
    def no_access() -> str:
        return _t(ru="🔴 У вас нет доступа", uz="🔴 Sizda ruxsat yo'q")

    @staticmethod
    def use_buttons() -> str:
        return _t(ru="Пользуйтесь кнопками 👇", uz="Tugmalardan foydalaning 👇")

    @staticmethod
    def file_unavailable() -> str:
        # Posted by the system rebuild (no per-user lang context) → both
        # languages at once, unlike the per-actor guard hints above.
        return "⚠️ файл недоступен / fayl mavjud emas"
