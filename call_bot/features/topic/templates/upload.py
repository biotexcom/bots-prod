"""Upload templates — CSV import flow."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class UploadTemplates:
    """Upload CSV flow messages."""

    @staticmethod
    def request_csv_file() -> str:
        return _t(ru="📎 Отправьте CSV файл с контактами")

    @staticmethod
    def import_result(*, total: int, imported: int, skipped: int) -> str:
        return _t(ru=f"✅ Импорт: {imported} из {total} новых, {skipped} уже в базе")

    @staticmethod
    def import_error(error: str) -> str:
        return _t(ru=f"❌ Ошибка импорта: {error}")

    @staticmethod
    def invalid_file() -> str:
        return _t(ru="⚠️ Отправьте файл в формате .csv")

    @staticmethod
    def processing() -> str:
        return _t(ru="⏳ Обрабатываю...")

    @staticmethod
    def file_too_large() -> str:
        return _t(ru="⚠️ Файл слишком большой (максимум 1 МБ)")

    @staticmethod
    def send_csv_file() -> str:
        return _t(ru="📎 Отправьте CSV файл")
