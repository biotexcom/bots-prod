"""Upload templates — CSV import flow."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class UploadTemplates:
    """Upload CSV flow messages."""

    @staticmethod
    def request_csv_file() -> str:
        return _t(
            ru="📎 Отправьте CSV файл с контактами",
            uz="📎 Kontaktlar bilan CSV fayl yuboring",
        )

    @staticmethod
    def import_result(*, total: int, imported: int, skipped: int) -> str:
        return _t(
            ru=f"✅ Импорт: {imported} из {total} новых, {skipped} уже в базе",
            uz=f"✅ Import: {imported} ta {total} dan yangi, {skipped} bazada bor",
        )

    @staticmethod
    def import_error(error: str) -> str:
        return _t(
            ru=f"❌ Ошибка импорта: {error}",
            uz=f"❌ Import xatosi: {error}",
        )

    @staticmethod
    def invalid_file() -> str:
        return _t(
            ru="⚠️ Отправьте файл в формате .csv",
            uz="⚠️ .csv formatdagi fayl yuboring",
        )

    @staticmethod
    def processing() -> str:
        return _t(ru="⏳ Обрабатываю...", uz="⏳ Qayta ishlanmoqda...")

    @staticmethod
    def file_too_large() -> str:
        return _t(
            ru="⚠️ Файл слишком большой (максимум 1 МБ)",
            uz="⚠️ Fayl juda katta (maksimum 1 MB)",
        )

    @staticmethod
    def send_csv_file() -> str:
        return _t(
            ru="📎 Отправьте CSV файл",
            uz="📎 CSV fayl yuboring",
        )
