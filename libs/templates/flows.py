"""Universal prompts for `libs/flows/` consumers (Phase S12 T11).

Replaces 12 per-flow prompt overrides with a single source of truth so the
UX stays consistent across every text-input + date-picker flow. Bilingual
via `libs.i18n._t(ru, uz)` resolved at call time per the user's
`_lang_var`.
"""

from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class FlowPrompts:
    """Bilingual prompt strings for text-input + date-picker flows.

    Used by every `TextInputLLMConfig.prompt_text` (one-step save) and every
    `DatePickerConfig.prompt_text` consumer in the potential pipeline.
    """

    @staticmethod
    def text_input() -> str:
        """Universal text-input prompt — `«Введите текст…»` / `«Matn kiriting…»`."""
        return _t(
            ru="<b>«Введите текст…»</b>",
            uz="<b>«Matn kiriting…»</b>",
        )

    @staticmethod
    def date_picker() -> str:
        """Universal date-picker title — `«Выбери дату»` / `«Sanani tanlang»`."""
        return _t(
            ru="<b>«Выбери дату»</b>",
            uz="<b>«Sanani tanlang»</b>",
        )


__all__ = ["FlowPrompts"]
