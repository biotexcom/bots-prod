"""Sub-card templates for 🥼 Doctor 1st (S40 Bug 9)."""

from __future__ import annotations

from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class SubDoctor1stTemplates:
    @staticmethod
    def btn_ok() -> str:
        return _t(ru="🟢 Подходит", uz="🟢 Mos keladi")

    @staticmethod
    def btn_treatment() -> str:
        return _t(ru="🤒 Лечение", uz="🤒 Davolash")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    @staticmethod
    def btn_rejected() -> str:
        return _t(ru="🔴 Не подходит", uz="🔴 Mos emas")

    @staticmethod
    def btn_reschedule() -> str:
        return _t(ru="📅 Перенести", uz="📅 Ko'chirish")

    @staticmethod
    def prompt_treatment_supplement() -> str:
        return _t(
            ru="<b>«⚠️ Дополни текущее лечение»</b>",
            uz="<b>«⚠️ Joriy davolashni to'ldiring»</b>",
        )
