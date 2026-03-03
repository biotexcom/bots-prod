"""Templates for topic feature — Russian only (owner topic)."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TopicTemplates:
    """Russian-only templates for the owner topic menu."""

    @staticmethod
    def menu_header() -> str:
        return "Панель управления"

    @staticmethod
    def request_csv_file() -> str:
        return "📎 Отправьте CSV файл с контактами"

    @staticmethod
    def import_result(*, total: int, imported: int, skipped: int) -> str:
        return f"✅ Импорт: {imported} из {total} новых, {skipped} уже в базе"

    @staticmethod
    def import_error(error: str) -> str:
        return f"❌ Ошибка импорта: {error}"

    @staticmethod
    def invalid_file() -> str:
        return "⚠️ Отправьте файл в формате .csv"

    @staticmethod
    def processing() -> str:
        return "⏳ Обрабатываю..."

    @staticmethod
    def cleared() -> str:
        return "✅ Очищено"

    @staticmethod
    def no_access() -> str:
        return "🚫 У вас нет доступа"

    @staticmethod
    def enter_manager_id() -> str:
        return "Введите Telegram ID менеджера"

    @staticmethod
    def manager_not_found() -> str:
        return "❌ Менеджер с таким ID не найден в базе"

    @staticmethod
    def manager_link(*, bot_username: str) -> str:
        return f"✅ Ссылка: https://t.me/{bot_username}"

    @staticmethod
    def invalid_manager_id() -> str:
        return "⚠️ Неверный формат, введите число"

    @staticmethod
    def btn_upload() -> str:
        return "📤 Загрузить CSV"

    @staticmethod
    def btn_clear() -> str:
        return "🗑 Очистить"

    @staticmethod
    def btn_add_manager() -> str:
        return "➕ Добавить менеджера"

    @staticmethod
    def format_name(*, name: str, real_name: str | None) -> str:
        if not real_name:
            return name
        parts = real_name.split()
        if len(parts) == 1:
            return parts[0]
        surname = parts[0]
        initials = ".".join(p[0] for p in parts[1:]) + "."
        return f"{surname} {initials}"

    @staticmethod
    def manager_list_header(*, page: int, total_pages: int) -> str:
        if total_pages <= 1:
            return "📋 Менеджеры:"
        return f"📋 Менеджеры (стр. {page}/{total_pages}):"

    @staticmethod
    def manager_list_item(
        *, index: int, display_name: str, is_active: bool, sip_line: str | None
    ) -> str:
        icon = "✅" if is_active else "❌"
        sip = f" — SIP: {sip_line}" if sip_line else ""
        return f"{index}. {icon} {display_name}{sip}"

    @staticmethod
    def manager_card(
        *,
        display_name: str,
        telegram_id: int,
        role: str,
        sip_line: str | None,
        is_active: bool,
    ) -> str:
        icon = "✅ Активна" if is_active else "❌ Неактивна"
        sip = sip_line or "—"
        return (
            f"👤 {display_name}\n"
            f"Telegram ID: {telegram_id}\n"
            f"Роль: {role}\n"
            f"SIP: {sip}\n"
            f"Статус: {icon}"
        )

    @staticmethod
    def btn_managers() -> str:
        return "👥 Менеджеры"

    @staticmethod
    def manager_deactivated() -> str:
        return "Менеджер деактивирован"

    @staticmethod
    def manager_activated() -> str:
        return "Менеджер активирован"

    @staticmethod
    def btn_deactivate() -> str:
        return "❌ Деактивировать"

    @staticmethod
    def btn_activate() -> str:
        return "✅ Активировать"

    @staticmethod
    def btn_back_to_list() -> str:
        return "◀️ К списку"

    @staticmethod
    def manager_list_empty() -> str:
        return "📋 Менеджеры:\n\nСписок пуст"
