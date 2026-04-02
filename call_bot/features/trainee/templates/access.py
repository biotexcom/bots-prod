"""Access, content filter, and start protection templates."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class AccessTemplates:
    """Texts for access middleware, content filter, and start protection."""

    @staticmethod
    def no_access() -> str:
        return _t(
            ru="У вас нет доступа",
            uz="Sizda ruxsat yo'q",
        )

    @staticmethod
    def deactivated() -> str:
        return _t(
            ru="Ваш доступ отключён",
            uz="Sizning ruxsatingiz bekor qilingan",
        )

    @staticmethod
    def text_only() -> str:
        return _t(
            ru="В этом боте нельзя писать",
            uz="Bu botda yozish mumkin emas",
        )
