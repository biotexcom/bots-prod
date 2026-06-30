"""Detail-sheet column headers for the .xlsx (docs/system/apps/qa/report.md
§«Report shape — column → event source»). Dataclass-template style per
templates.md CRITICAL #2/#3 — every string goes through `_t(ru=…, uz=…)` and
reads the per-request `_lang_var`."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class HeaderTemplates:
    # Number of detailed-table columns (stable across languages). ClassVar (not a
    # dataclass field) so it stays a real class attribute under slots=True.
    COLUMN_COUNT: ClassVar[int] = 14

    @staticmethod
    def column_headers() -> list[str]:
        return [
            _t(ru="Девушка", uz="Qiz"),
            _t(ru="Источник", uz="Manba"),
            _t(ru="Заявка", uz="Ariza"),
            _t(ru="Добавлена", uz="Qo'shilgan"),
            _t(ru="Программа", uz="Dastur"),
            _t(ru="Действие", uz="Harakat"),
            _t(ru="Создано", uz="Yaratilgan"),
            _t(ru="Старт", uz="Boshlanish"),
            _t(ru="День", uz="Kun"),
            _t(ru="Срок", uz="Muddat"),
            _t(ru="Перенос", uz="Ko'chirish"),
            _t(ru="Закрыто", uz="Yopilgan"),
            _t(ru="Статус", uz="Holat"),
            _t(ru="Полный текст", uz="To'liq matn"),
        ]
