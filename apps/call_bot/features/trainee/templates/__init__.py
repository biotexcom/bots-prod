"""Trainee feature templates — re-exports all template classes."""

from apps.call_bot.features.trainee.templates.batch_list import BatchListTemplates
from apps.call_bot.features.trainee.templates.contact_card import ContactCardTemplates
from apps.call_bot.features.trainee.templates.disposition import DispositionTemplates
from apps.call_bot.features.trainee.templates.history import (
    HistoryTemplates,
    render_history_block,
)

__all__ = [
    "BatchListTemplates",
    "ContactCardTemplates",
    "DispositionTemplates",
    "HistoryTemplates",
    "render_history_block",
]
