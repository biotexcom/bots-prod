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
    def write_in_girl_topic() -> str:
        """fix-3 §4.19: General carries board cards only — the hint that names
        where the message she just wrote actually belongs."""
        return _t(
            ru="Пишите в топик девушки",
            uz="Faqat qizning mavzusida yozing — u yerga yozing",
        )

    @staticmethod
    def file_unavailable() -> str:
        # Posted by the system rebuild (no per-user lang context) → both
        # languages at once, unlike the per-actor guard hints above.
        return "⚠️ файл недоступен / fayl mavjud emas"

    @staticmethod
    def topic_opened() -> str:
        # 📂 Mavzu toast after a (re)create — the button is already repainted 🟢.
        return _t(ru="Топик открыт", uz="Mavzu ochildi")

    @staticmethod
    def flood_wait(seconds: int) -> str:
        return _t(
            ru=f"Слишком часто — попробуйте через {seconds} секунд",
            uz=f"Juda tez-tez — {seconds} soniyadan keyin qayta urinib ko'ring",
        )
