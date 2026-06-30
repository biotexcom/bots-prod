from __future__ import annotations

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup

from apps.qa.features.qa_assistant.templates import QATemplates
from libs.telegram.colored_button import styled_button


class ReportOpenCb(CallbackData, prefix="repopen"):
    """Tap on the Home [📊 Отчёт по Потенциальным] button → open the picker."""


def build_home_keyboard() -> InlineKeyboardMarkup:
    """The assistant Home keyboard: one BLUE report button below the intro."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                styled_button(
                    QATemplates.report_button(), ReportOpenCb().pack(), style="primary"
                )
            ]
        ]
    )
