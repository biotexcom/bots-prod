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
            uz="Сизда рухсат йўқ",
        )

    @staticmethod
    def deactivated() -> str:
        return _t(
            ru="Ваш доступ отключён",
            uz="Сизнинг рухсатингиз бекор қилинган",
        )

    @staticmethod
    def text_only() -> str:
        return _t(
            ru="В этом боте нельзя писать",
            uz="Бу ботда ёзиш мумкин эмас",
        )

    @staticmethod
    def start_blocked() -> str:
        return _t(
            ru="\u23f3 Дождитесь результата звонка",
            uz="\u23f3 Qo'ng'iroq natijasini kuting",
        )
