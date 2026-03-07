"""Menu templates — header, buttons, access."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class MenuTemplates:
    """Menu header, buttons, and access messages."""

    @staticmethod
    def menu_header() -> str:
        return _t(ru="Панель управления", uz="Boshqaruv paneli")

    @staticmethod
    def no_access() -> str:
        return _t(ru="У вас нет доступа", uz="Sizda ruxsat yo'q")

    @staticmethod
    def use_menu_buttons() -> str:
        return _t(
            ru="Используйте кнопки меню",
            uz="Menyu tugmalaridan foydalaning",
        )

    @staticmethod
    def btn_upload() -> str:
        return _t(ru="📤 Загрузить CSV", uz="📤 CSV yuklash")

    @staticmethod
    def btn_clear() -> str:
        return _t(ru="🗑 Очистить", uz="🗑 Tozalash")

    @staticmethod
    def btn_add_manager() -> str:
        return _t(ru="➕ Добавить менеджера", uz="➕ Menejer qo'shish")

    @staticmethod
    def btn_managers() -> str:
        return _t(ru="👥 Менеджеры", uz="👥 Menejerlar")
