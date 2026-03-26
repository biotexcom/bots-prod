"""Menu templates — header and buttons."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class MenuTemplates:
    """Menu header and button labels."""

    @staticmethod
    def menu_header() -> str:
        return _t(ru="Панель управления")

    @staticmethod
    def btn_upload() -> str:
        return _t(ru="📤 Загрузить CSV")

    @staticmethod
    def btn_clear() -> str:
        return _t(ru="🗑 Очистить")

    @staticmethod
    def btn_add_manager() -> str:
        return _t(ru="➕ Добавить менеджера")

    @staticmethod
    def btn_managers() -> str:
        return _t(ru="👥 Менеджеры")
