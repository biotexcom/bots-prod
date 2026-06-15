"""QaSurface — the assistant Home surface (text + optional keyboard).

Lives in libs/ so BOTH `call_bot.services.protocols` (the tab coordinator's
QATabHandler Protocol) and `qa.services.qa_tab_service` import it without a
cross-feature dependency."""

from __future__ import annotations

from dataclasses import dataclass

from aiogram.types import InlineKeyboardMarkup


@dataclass(frozen=True, slots=True)
class QaSurface:
    text: str
    keyboard: InlineKeyboardMarkup | None
