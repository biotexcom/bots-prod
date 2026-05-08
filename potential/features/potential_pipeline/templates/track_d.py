"""Bilingual templates for Track D (DIF + Flight)."""

from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class TrackDMainLineTemplates:
    @staticmethod
    def dif_rescheduled(*, day_month: str) -> str:
        return _t(
            ru=f"💉 <b>ДИФ</b> {day_month}",
            uz=f"💉 <b>DIF</b> {day_month}",
        )

    @staticmethod
    def dif_rescheduled_with_short(*, day_month: str, short: str) -> str:
        return _t(
            ru=f"💉 <b>ДИФ</b> {day_month}\n«{short}»",
            uz=f"💉 <b>DIF</b> {day_month}\n«{short}»",
        )

    @staticmethod
    def dif_injected(*, day_month: str) -> str:
        return _t(
            ru=f"✅ <b>ДИФ</b> {day_month}",
            uz=f"✅ <b>DIF</b> {day_month}",
        )

    @staticmethod
    def dif_skipped(*, day_month: str, short: str) -> str:
        return _t(
            ru=f"❌ <b>ДИФ</b> {day_month}\n«{short}»",
            uz=f"❌ <b>DIF</b> {day_month}\n«{short}»",
        )

    @staticmethod
    def flight_rescheduled(*, day_month: str) -> str:
        return _t(
            ru=f"✈️ <b>Улёт</b> {day_month}",
            uz=f"✈️ <b>Uchish</b> {day_month}",
        )

    @staticmethod
    def flight_rescheduled_with_short(*, day_month: str, short: str) -> str:
        return _t(
            ru=f"✈️ <b>Улёт</b> {day_month}\n«{short}»",
            uz=f"✈️ <b>Uchish</b> {day_month}\n«{short}»",
        )

    @staticmethod
    def flight_not_flown(*, day_month: str, short: str) -> str:
        return _t(
            ru=f"❌ <b>Улёт</b> {day_month}\n«{short}»",
            uz=f"❌ <b>Uchish</b> {day_month}\n«{short}»",
        )


@dataclass(frozen=True, slots=True)
class SubDifTemplates:
    @staticmethod
    def body() -> str:
        return _t(ru="💉 ДИФ", uz="💉 DIF")

    @staticmethod
    def btn_injected() -> str:
        return _t(ru="✅ Уколола", uz="✅ Yuborildi")

    @staticmethod
    def btn_skipped() -> str:
        return _t(ru="❌ Не уколола", uz="❌ Yuborilmadi")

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
        return _t(ru="✅ Улетела", uz="✅ Uchib ketdi")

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
    "TrackDMainLineTemplates",
]
