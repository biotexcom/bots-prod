"""Bilingual texts for `TopicGroupGuard` (design §3.12). RU/UZ pairs are the
canonical source; the lab surface is UZ."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class TopicGroupTemplates:
    @staticmethod
    def no_access() -> str:
        return _t(ru="🔴 У вас нет доступа", uz="🔴 Sizda ruxsat yo'q")

    @staticmethod
    def use_buttons() -> str:
        return _t(ru="Пользуйтесь кнопками 👇", uz="Tugmalardan foydalaning 👇")
