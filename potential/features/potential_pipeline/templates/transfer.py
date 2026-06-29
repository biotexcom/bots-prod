from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class TransferTemplates:
    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    @staticmethod
    def prompt() -> str:
        return _t(ru="Передать кому?", uz="Kimga topshirish?")

    @staticmethod
    def no_managers() -> str:
        return _t(
            ru="Нет доступных менеджеров",
            uz="Menejerlar yo'q",
        )

    @staticmethod
    def transfer_failed() -> str:
        return _t(
            ru="⚠️ Не получилось. Открой карточку заново и попробуй ещё раз",
            uz="⚠️ Bo'lmadi. Kartani qaytadan oching va yana urinib ko'ring",
        )

    @staticmethod
    def success(name: str) -> str:
        return _t(
            ru=f"✅ Передана → {name}",
            uz=f"✅ Topshirildi → {name}",
        )
