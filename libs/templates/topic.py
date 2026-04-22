"""Shared topic templates — middleware texts + common handlers."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class TopicTemplates:
    """Shared topic texts consumed by the potential pipeline (and future topic features)."""

    @staticmethod
    def no_access() -> str:
        return _t(
            ru="⛔ Нет доступа к этому топику",
            uz="⛔ Bu topikka ruxsat yo'q",
        )

    @staticmethod
    def use_menu_buttons() -> str:
        return _t(
            ru="👆 Используйте кнопки меню",
            uz="👆 Menyu tugmalaridan foydalaning",
        )

    @staticmethod
    def cleared() -> str:
        return _t(
            ru="🗑 Сообщения удалены",
            uz="🗑 Xabarlar o'chirildi",
        )
