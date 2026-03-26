"""Shared topic templates — middleware texts + common handlers."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class TopicTemplates:
    """Texts shared between all topic features (call_bot + visa_bot)."""

    @staticmethod
    def no_access() -> str:
        return _t(ru="⛔ Нет доступа к этому топику")

    @staticmethod
    def use_menu_buttons() -> str:
        return _t(ru="👆 Используйте кнопки меню")

    @staticmethod
    def cleared() -> str:
        return _t(ru="🗑 Сообщения удалены")
