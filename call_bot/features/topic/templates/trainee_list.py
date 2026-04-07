"""Trainee list templates — manager management views."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class TraineeListTemplates:
    """Manager list and card messages."""

    @staticmethod
    def format_name(*, pseudonym: str, real_name: str | None) -> str:
        if not real_name:
            return pseudonym
        parts = real_name.split()
        if len(parts) == 1:
            return parts[0]
        surname = parts[0]
        initials = ".".join(p[0] for p in parts[1:]) + "."
        return f"{surname} {initials}"

    @staticmethod
    def manager_list_header(*, page: int, total_pages: int) -> str:
        if total_pages <= 1:
            return _t(ru="📋 Менеджеры:")
        return _t(ru=f"📋 Менеджеры (стр. {page}/{total_pages}):")

    @staticmethod
    def manager_list_item(*, index: int, display_name: str, is_active: bool) -> str:
        icon = "✅" if is_active else "❌"
        return f"{index}. {icon} {display_name}"

    @staticmethod
    def manager_list_empty() -> str:
        return _t(ru="📋 Менеджеры:\n\nСписок пуст")

    @staticmethod
    def manager_card(
        *,
        display_name: str,
        telegram_id: int,
        role: str,
        is_active: bool,
    ) -> str:
        icon = "✅ Активна" if is_active else "❌ Неактивна"
        return (
            f"👤 {display_name}\n"
            f"Telegram ID: {telegram_id}\n"
            f"Роль: {role}\n"
            f"Статус: {icon}"
        )

    @staticmethod
    def manager_not_found() -> str:
        return _t(ru="❌ Менеджер с таким ID не найден в базе")

    @staticmethod
    def manager_deactivated() -> str:
        return _t(ru="Менеджер деактивирован")

    @staticmethod
    def manager_activated() -> str:
        return _t(ru="Менеджер активирован")

    @staticmethod
    def btn_deactivate() -> str:
        return _t(ru="❌ Деактивировать")

    @staticmethod
    def btn_activate() -> str:
        return _t(ru="✅ Активировать")

    @staticmethod
    def btn_back_to_list() -> str:
        return _t(ru="◀️ К списку")
