"""Bot message templates -- all user-facing texts in one place."""

from dataclasses import dataclass

_HEADER = "\U0001f4cb Карточка контакта"


@dataclass(frozen=True, slots=True)
class ManagerTemplates:
    """Manager-facing message templates. All methods are @staticmethod."""

    @staticmethod
    def batch_header(*, count: int) -> str:
        return f"\U0001f4cb Контакты для обзвона ({count}):"

    @staticmethod
    def batch_empty() -> str:
        return "\u2705 Нет контактов для обзвона. Все контакты обработаны!"

    @staticmethod
    def contact_card(
        *,
        phone: str,
        name: str | None,
        city: str | None,
        age: int | None,
        height: int | None,
        weight: int | None,
        children_count: int | None,
        has_cesarean: bool | None,
        blood_type: str | None,
    ) -> str:
        lines: list[str] = [_HEADER]
        lines.append(f"\U0001f4de {phone}")
        if name is not None:
            lines.append(f"\U0001f464 {name}")
        if city is not None:
            lines.append(f"\U0001f3d9 {city}")
        if age is not None:
            lines.append(f"\U0001f382 Возраст: {age}")
        if height is not None:
            lines.append(f"\U0001f4cf Рост: {height} см")
        if weight is not None:
            lines.append(f"\u2696\ufe0f Вес: {weight} кг")
        if children_count is not None:
            lines.append(f"\U0001f476 Детей: {children_count}")
        if has_cesarean is not None:
            text = "Да" if has_cesarean else "Нет"
            lines.append(f"\U0001f3e5 Кесарево: {text}")
        if blood_type is not None:
            lines.append(f"\U0001fa78 Группа крови: {blood_type}")
        return "\n".join(lines)

    @staticmethod
    def call_result_saved(*, reached: bool) -> str:
        if reached:
            return "\u2705 Результат сохранён: Дозвонилась"
        return "\u274c Результат сохранён: Не дозвонилась"


@dataclass(frozen=True, slots=True)
class AdminTemplates:
    """Admin-facing message templates. All methods are @staticmethod."""

    @staticmethod
    def request_csv_file() -> str:
        return (
            "\U0001f4c1 Отправьте CSV файл с контактами.\nОбязательная колонка: phone"
        )

    @staticmethod
    def import_result(
        *,
        total: int,
        imported: int,
        skipped: int,
        errors: list[str],
    ) -> str:
        lines = [f"\u2705 Импорт завершён: {imported} из {total}"]
        if skipped:
            lines.append(f"\u23ed Пропущено дубликатов: {skipped}")
        if errors:
            lines.append(f"\u26a0\ufe0f Ошибок: {len(errors)}")
        return "\n".join(lines)

    @staticmethod
    def import_error(message: str) -> str:
        return f"\u274c Ошибка импорта: {message}"

    @staticmethod
    def invalid_file() -> str:
        return "\u26a0\ufe0f Отправьте файл в формате .csv"
