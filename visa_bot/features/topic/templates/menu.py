"""Menu templates — header and button texts."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class MenuTemplates:
    """Visa topic menu UI texts."""

    @staticmethod
    def header() -> str:
        return _t(ru="VISA Bot — Панель управления\n\nВыберите действие:")

    @staticmethod
    def btn_add_girl() -> str:
        return _t(ru="➕ Добавить девушку")

    @staticmethod
    def btn_girl_list() -> str:
        return _t(ru="📋 Список")

    @staticmethod
    def btn_clear() -> str:
        return _t(ru="🧹 Очистить")
