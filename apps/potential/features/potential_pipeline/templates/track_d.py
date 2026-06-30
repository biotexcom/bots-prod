"""Bilingual templates for Track D (DIF + Flight)."""

from __future__ import annotations

from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class SubDifTemplates:
    @staticmethod
    def body() -> str:
        return _t(ru="💉 ДИФ", uz="💉 DIF")

    @staticmethod
    def btn_injected() -> str:
        return _t(ru="🟢 Уколола", uz="🟢 Yuborildi")

    @staticmethod
    def btn_skipped() -> str:
        return _t(ru="❌ Отменить", uz="❌ Bekor qilish")

    @staticmethod
    def btn_reschedule() -> str:
        return _t(ru="📅 Перенести", uz="📅 Ko'chirish")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")


@dataclass(frozen=True, slots=True)
class SubFinalNewTemplates:
    @staticmethod
    def body() -> str:
        return _t(ru="✈️ Вылет", uz="✈️ Parvoz")

    @staticmethod
    def btn_flown() -> str:
        return _t(ru="🟢 Улетела", uz="🟢 Uchib ketdi")

    @staticmethod
    def btn_not_flown() -> str:
        return _t(ru="❌ Не улетела", uz="❌ Uchib ketmadi")

    @staticmethod
    def btn_reschedule() -> str:
        return _t(ru="📅 Перенести", uz="📅 Ko'chirish")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")


__all__ = [
    "SubDifTemplates",
    "SubFinalNewTemplates",
]
