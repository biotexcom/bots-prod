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

    `text_input()` — used by every `TextInputLLMConfig.prompt_text` consumer.
    `date_picker()` — used directly by compound-flow stage-2 handlers.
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

    @staticmethod
    def date_picker_analyses() -> str:
        return _t(ru="<b>«🧪 Выбери дату»</b>", uz="<b>«🧪 Sanani tanlang»</b>")

    @staticmethod
    def date_picker_doctor() -> str:
        return _t(ru="<b>«🥼 Выбери дату»</b>", uz="<b>«🥼 Sanani tanlang»</b>")

    @staticmethod
    def date_picker_doctor_2nd() -> str:
        return _t(ru="<b>«🥼🥼 Выбери дату»</b>", uz="<b>«🥼🥼 Sanani tanlang»</b>")

    @staticmethod
    def date_picker_doctor_rejected() -> str:
        return _t(ru="<b>«🔴 🥼 Выбери дату»</b>", uz="<b>«🔴 🥼 Sanani tanlang»</b>")

    @staticmethod
    def date_picker_treatment() -> str:
        return _t(ru="<b>«🤒 Выбери дату»</b>", uz="<b>«🤒 Sanani tanlang»</b>")

    @staticmethod
    def date_picker_period() -> str:
        return _t(ru="<b>«🌙 Выбери дату»</b>", uz="<b>«🌙 Sanani tanlang»</b>")

    @staticmethod
    def date_picker_coke() -> str:
        return _t(ru="<b>«💊 Выбери дату»</b>", uz="<b>«💊 Sanani tanlang»</b>")

    @staticmethod
    def date_picker_other() -> str:
        return _t(ru="<b>«📋 Выбери дату»</b>", uz="<b>«📋 Sanani tanlang»</b>")

    @staticmethod
    def date_picker_dif() -> str:
        return _t(ru="<b>«💉 Выбери дату»</b>", uz="<b>«💉 Sanani tanlang»</b>")

    @staticmethod
    def date_picker_flight() -> str:
        return _t(ru="<b>«✈️ Выбери дату»</b>", uz="<b>«✈️ Sanani tanlang»</b>")

    @staticmethod
    def flow_cancel_label() -> str:
        return _t(
            ru="◀ Отмена",
            uz="◀ Bekor qilish",
        )

    @staticmethod
    def calendar_cancel_label() -> str:
        return FlowPrompts.flow_cancel_label()

    @staticmethod
    def llm_processing_toast() -> str:
        return _t(
            ru="⏳ Подождите, обрабатываю...",
            uz="⏳ Kuting, qayta ishlanmoqda...",
        )


async def flow_prompt_text_input(
    _telegram_id: int,
    _entity_id: int,
    _lang: str,
) -> str:
    """Phase S13 sub-scope E — single async prompt for all text-input flows.

    Wraps `FlowPrompts.text_input()` to match the `AsyncStrGetter` signature
    (`Callable[[int, int, str], Awaitable[str]]`) expected by
    `TextInputLLMConfig.prompt_text`. Args are intentionally unused —
    trainee's context is implicit from the button she just tapped.
    """
    return FlowPrompts.text_input()


async def flow_prompt_analyses(
    _telegram_id: int,
    _entity_id: int,
    _lang: str,
) -> str:
    return _t(
        ru="<b>«🧪 Введите текст…»</b>",
        uz="<b>«🧪 Matn kiriting…»</b>",
    )


async def flow_prompt_doctor_rejected(
    _telegram_id: int,
    _entity_id: int,
    _lang: str,
) -> str:
    return _t(
        ru="<b>«🔴 🥼 Введите текст…»</b>",
        uz="<b>«🔴 🥼 Matn kiriting…»</b>",
    )


async def flow_prompt_treatment(
    _telegram_id: int,
    _entity_id: int,
    _lang: str,
) -> str:
    return _t(
        ru="<b>«🤒 Введите текст…»</b>",
        uz="<b>«🤒 Matn kiriting…»</b>",
    )


async def flow_prompt_period(
    _telegram_id: int,
    _entity_id: int,
    _lang: str,
) -> str:
    return _t(
        ru="<b>«🌙 Введите текст…»</b>",
        uz="<b>«🌙 Matn kiriting…»</b>",
    )


async def flow_prompt_coke(
    _telegram_id: int,
    _entity_id: int,
    _lang: str,
) -> str:
    return _t(
        ru="<b>«💊 Введите текст…»</b>",
        uz="<b>«💊 Matn kiriting…»</b>",
    )


async def flow_prompt_other(
    _telegram_id: int,
    _entity_id: int,
    _lang: str,
) -> str:
    return _t(
        ru="<b>«📋 Введите текст…»</b>",
        uz="<b>«📋 Matn kiriting…»</b>",
    )


async def flow_prompt_dif(
    _telegram_id: int,
    _entity_id: int,
    _lang: str,
) -> str:
    return _t(
        ru="<b>«💉 Введите текст…»</b>",
        uz="<b>«💉 Matn kiriting…»</b>",
    )


async def flow_prompt_flight(
    _telegram_id: int,
    _entity_id: int,
    _lang: str,
) -> str:
    return _t(
        ru="<b>«✈️ Введите текст…»</b>",
        uz="<b>«✈️ Matn kiriting…»</b>",
    )


async def flow_prompt_archive(
    _telegram_id: int,
    _entity_id: int,
    _lang: str,
) -> str:
    return _t(
        ru="<b>«📦 Введите текст…»</b>",
        uz="<b>«📦 Matn kiriting…»</b>",
    )


async def flow_prompt_return_queue(
    _telegram_id: int,
    _entity_id: int,
    _lang: str,
) -> str:
    return _t(
        ru="<b>«↩️ Введите текст…»</b>",
        uz="<b>«↩️ Matn kiriting…»</b>",
    )


__all__ = [
    "FlowPrompts",
    "flow_prompt_analyses",
    "flow_prompt_archive",
    "flow_prompt_coke",
    "flow_prompt_dif",
    "flow_prompt_doctor_rejected",
    "flow_prompt_flight",
    "flow_prompt_other",
    "flow_prompt_period",
    "flow_prompt_return_queue",
    "flow_prompt_text_input",
    "flow_prompt_treatment",
]
