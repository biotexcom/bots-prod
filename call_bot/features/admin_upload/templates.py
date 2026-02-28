"""Admin upload templates — Russian-only (owner feature in topic)."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AdminUploadTemplates:
    """Owner-facing texts for CSV upload flow. Always Russian."""

    @staticmethod
    def request_csv_file() -> str:
        return (
            "\U0001f4c1 Отправьте CSV файл с контактами.\nОбязательная колонка: phone"
        )

    @staticmethod
    def import_result(*, total: int, imported: int, skipped: int) -> str:
        lines = [f"\u2705 Импорт: {imported} из {total}"]
        if skipped:
            lines.append(f"\u23ed Уже в базе: {skipped}")
        return "\n".join(lines)

    @staticmethod
    def import_error(message: str) -> str:
        return f"\u274c Ошибка импорта: {message}"

    @staticmethod
    def invalid_file() -> str:
        return "\u26a0\ufe0f Отправьте файл в формате .csv"
