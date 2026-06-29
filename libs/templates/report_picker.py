"""Shared period-picker for report tools (Потенциальные now, Обзвон in MCP2).
All buttons BLUE (style="primary"). 6 fixed windows + ◀ Назад. The window
labels are bilingual; the report's inner content (also bilingual) lives in
potential/services/report/display_tokens.py."""

from __future__ import annotations

from typing import Literal

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.core.i18n import _t
from libs.reporting.report_window import WindowKind
from libs.telegram.colored_button import styled_button

type PickerKind = WindowKind | Literal["back"]


class ReportPeriodCb(CallbackData, prefix="rep"):
    kind: PickerKind


def period_picker_title() -> str:
    return _t(
        ru="📊 <b>Отчёт по Потенциальным</b>\n\nЗа какой период собрать?\n"
        "<i>другой период — напишите словами</i>",
        uz="📊 <b>Potensial bo'yicha hisobot</b>\n\nQaysi davr uchun yig'amiz?\n"
        "<i>boshqa davr — so'z bilan yozing</i>",
    )


def _label(kind: WindowKind) -> str:
    match kind:
        case "today":
            return _t(ru="Сегодня", uz="Bugun")
        case "yesterday":
            return _t(ru="Вчера", uz="Kecha")
        case "last_7d":
            return _t(ru="7 дней", uz="7 kun")
        case "last_14d":
            return _t(ru="14 дней", uz="14 kun")
        case "this_month":
            return _t(ru="Этот месяц", uz="Shu oy")
        case "last_month":
            return _t(ru="Прошлый месяц", uz="O'tgan oy")


def _back_label() -> str:
    return _t(ru="◀ Назад", uz="◀ Orqaga")


def build_period_keyboard() -> InlineKeyboardMarkup:
    def b(kind: WindowKind) -> InlineKeyboardButton:
        return styled_button(
            _label(kind), ReportPeriodCb(kind=kind).pack(), style="primary"
        )

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [b("today"), b("yesterday")],
            [b("last_7d"), b("last_14d")],
            [b("this_month"), b("last_month")],
            [
                styled_button(
                    _back_label(), ReportPeriodCb(kind="back").pack(), style="primary"
                )
            ],
        ]
    )
