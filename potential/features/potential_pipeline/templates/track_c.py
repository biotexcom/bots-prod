"""Bilingual templates for Track C ("Другое") -- entry compound flow,
sub-card, dynamic hints, cancel flow.

Bilingual via `_t(ru, uz)` per `.claude/rules/templates.md`. Plurals via
`libs.i18n._plural_ru` (Russian) -- Uzbek uses `_plural_uz` directly.
"""

from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _lang_var, _plural_ru, _plural_uz, _t


# --- Phase S14 §7.7 Rule 9 — Track C track-line (Y-format) ---


@dataclass(frozen=True, slots=True)
class TrackCMainLineTemplates:
    """Y-format track-line string per Track C main-card state (S14 §7.7 Rule 9).

    Trainee-supplied data (`short`) is HTML-escaped at the boundary in the
    line builder — these template methods receive already-escaped values.
    The blockquote `<blockquote expandable>{full_*}</blockquote>` is appended
    by the main-card body builder, NOT here.
    """

    @staticmethod
    def track_c_active(*, day_month: str, short: str) -> str:
        """Active "Другое" — `🔖` + «short» on next line."""
        return _t(
            ru=f"🔖 <b>Другое</b> {day_month}\n«{short}»",
            uz=f"🔖 <b>Boshqa</b> {day_month}\n«{short}»",
        )

    @staticmethod
    def track_c_closed_success(*, day_month: str) -> str:
        """Active "Другое" closed with [✅ Готово] — no LLM short."""
        return _t(
            ru=f"✅ <b>Другое</b> {day_month}",
            uz=f"✅ <b>Boshqa</b> {day_month}",
        )

    @staticmethod
    def track_c_closed_negative(*, day_month: str, short: str) -> str:
        """Active "Другое" cancelled — `❌` + «short» on next line."""
        return _t(
            ru=f"❌ <b>Другое</b> {day_month}\n«{short}»",
            uz=f"❌ <b>Boshqa</b> {day_month}\n«{short}»",
        )


# --- Sub-card "Другое" templates ---


@dataclass(frozen=True, slots=True)
class SubOtherTemplates:
    """Texts for the active "Другое" sub-card.

    Header includes description + "до DD.MM.YYYY". When `extension_count > 0`
    the renderer appends `extension_count_suffix(n)` -- "(перенесено N раз)".
    Dynamic hints follow `other-flow.md` table:

    | Days from end_date | Text                                |
    |--------------------|-------------------------------------|
    |              ≥3    | 💡 Осталось N дней                  |
    |              1–2   | ⏰ Осталось N дня                   |
    |              0     | ⏰ Сегодня срок                     |
    |             -1..-7 | ⚠️ Срок прошёл N дней назад         |
    |             -8 ↓   | 🔴 Срок прошёл N дней — определись  |

    `_plural_ru(n, "день", "дня", "дней")` is applied for the `N` placeholder
    in the Russian branch. Uzbek uses `_plural_uz(n, "kun", "kun")` (no
    plural inflection in Uzbek for "kun").
    """

    @staticmethod
    def header(*, description: str, end_iso: str) -> str:
        return _t(
            ru=f"💭 {description} до {end_iso}",
            uz=f"💭 {description} {end_iso} gacha",
        )

    @staticmethod
    def header_with_extension(
        *, description: str, end_iso: str, count_word: str
    ) -> str:
        return _t(
            ru=f"💭 {description} до {end_iso} (перенесено {count_word})",
            uz=f"💭 {description} {end_iso} gacha (ko'chirildi {count_word})",
        )

    @staticmethod
    def hint_more_than_3_days(days: int) -> str:
        if _lang_var.get() == "uz":
            return f"💡 {days} {_plural_uz(days, 'kun', 'kun')} qoldi"
        return f"💡 Осталось {days} {_plural_ru(days, 'день', 'дня', 'дней')}"

    @staticmethod
    def hint_1_to_2_days(days: int) -> str:
        if _lang_var.get() == "uz":
            return f"⏰ {days} {_plural_uz(days, 'kun', 'kun')} qoldi"
        return f"⏰ Осталось {days} {_plural_ru(days, 'день', 'дня', 'дней')}"

    @staticmethod
    def hint_today() -> str:
        return _t(ru="⏰ Сегодня срок", uz="⏰ Bugun muddati")

    @staticmethod
    def hint_overdue_1_to_7(days: int) -> str:
        if _lang_var.get() == "uz":
            return f"⚠️ Muddat {days} {_plural_uz(days, 'kun', 'kun')} oldin o'tdi"
        return f"⚠️ Срок прошёл {days} {_plural_ru(days, 'день', 'дня', 'дней')} назад"

    @staticmethod
    def hint_overdue_8_plus(days: int) -> str:
        if _lang_var.get() == "uz":
            return (
                f"🔴 Muddat {days} {_plural_uz(days, 'kun', 'kun')} oldin o'tdi"
                " — qaror qil"
            )
        return (
            f"🔴 Срок прошёл {days} "
            f"{_plural_ru(days, 'день', 'дня', 'дней')} — определись"
        )

    @staticmethod
    def extension_count_suffix(n: int) -> str:
        """Plural-correct "(перенесено N раз)" suffix."""
        if _lang_var.get() == "uz":
            return f"{n} marta"
        return f"{n} {_plural_ru(n, 'раз', 'раза', 'раз')}"

    @staticmethod
    def btn_done() -> str:
        return _t(ru="✅ Готово", uz="✅ Tayyor")

    @staticmethod
    def btn_reschedule() -> str:
        return _t(ru="📅 Перенести", uz="📅 Ko'chirish")

    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="❌ Отменить", uz="❌ Bekor qilish")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    @staticmethod
    def btn_cancel_step() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")

    @staticmethod
    def picker_title_reschedule() -> str:
        return _t(
            ru='💭 Перенести "Другое"\n\nНовая дата:',
            uz='💭 "Boshqa" ni ko\'chirish\n\nYangi sana:',
        )


# --- Entry compound flow texts (text + LLM + calendar) ---


@dataclass(frozen=True, slots=True)
class OtherFlowTemplates:
    """Texts for the entry compound 2-stage flow ([💭 Другое] click)."""

    @staticmethod
    def prompt_text(telegram_id: int, entity_id: int, lang: str) -> str:
        _ = telegram_id, entity_id, lang
        return _t(
            ru=(
                "💭 Другое\n\n"
                "Опиши причину\n"
                "(например: кредит, муж, грудное вскармливание)"
            ),
            uz=("💭 Boshqa\n\nSababini yozing\n(masalan: kredit, er, emizish)"),
        )

    @staticmethod
    def confirm_text(
        telegram_id: int,
        entity_id: int,
        lang: str,
        *,
        original: str,
        normalized: str,
    ) -> str:
        _ = telegram_id, entity_id, lang
        return _t(
            ru=(
                "💭 Другое\n\n"
                f"Ты написала: {original}\n"
                f"Исправил: {normalized}\n\n"
                "Так правильно?"
            ),
            uz=(
                "💭 Boshqa\n\n"
                f"Yozdingiz: {original}\n"
                f"To'g'irladim: {normalized}\n\n"
                "Shunday to'g'rimi?"
            ),
        )

    @staticmethod
    def manual_prompt_text(telegram_id: int, entity_id: int, lang: str) -> str:
        _ = telegram_id, entity_id, lang
        return _t(
            ru="💭 Другое\n\nНапиши своими словами как правильно",
            uz="💭 Boshqa\n\nO'z so'zlaringiz bilan to'g'ri yozing",
        )

    @staticmethod
    def llm_failed_text(
        telegram_id: int,
        entity_id: int,
        lang: str,
        *,
        original: str,
        normalized: str,
    ) -> str:
        _ = telegram_id, entity_id, lang, normalized
        return _t(
            ru=(
                "💭 Другое\n\n"
                f'Твой текст: "{original}"\n\n'
                "⚠️ Не получилось обработать автоматически — проверь и подтверди."
            ),
            uz=(
                "💭 Boshqa\n\n"
                f'Matningiz: "{original}"\n\n'
                "⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang."
            ),
        )

    @staticmethod
    def calendar_title(description: str) -> str:
        return _t(
            ru=f'💭 Другое: "{description}"\n\nДо какой даты ждём?',
            uz=f'💭 Boshqa: "{description}"\n\nQaysi sanagacha kutamiz?',
        )

    @staticmethod
    def btn_save() -> str:
        return _t(ru="✅ Сохранить", uz="✅ Saqlash")

    @staticmethod
    def btn_edit() -> str:
        return _t(ru="✏️ Исправить", uz="✏️ To'g'irlash")

    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")


# --- Cancel flow templates (TextInputWithLLMFlow on [❌ Отменить]) ---


@dataclass(frozen=True, slots=True)
class OtherCancelTemplates:
    """Texts for the [❌ Отменить] cancel-reason TextInputWithLLMFlow."""

    @staticmethod
    def prompt() -> str:
        return _t(
            ru='❌ Отменить "Другое"\n\nНапиши причину',
            uz='❌ "Boshqa" ni bekor qilish\n\nSababini yozing',
        )

    @staticmethod
    def confirm(*, original: str, normalized: str) -> str:
        return _t(
            ru=(
                '❌ Отменить "Другое"\n\n'
                f"Ты написала: {original}\n"
                f"Исправил: {normalized}\n\n"
                "Так правильно?"
            ),
            uz=(
                '❌ "Boshqa" ni bekor qilish\n\n'
                f"Yozdingiz: {original}\n"
                f"To'g'irladim: {normalized}\n\n"
                "Shunday to'g'rimi?"
            ),
        )

    @staticmethod
    def manual_prompt() -> str:
        return _t(
            ru='❌ Отменить "Другое"\n\nНапиши своими словами как правильно',
            uz=(
                "❌ \"Boshqa\" ni bekor qilish\n\nO'z so'zlaringiz bilan to'g'ri yozing"
            ),
        )

    @staticmethod
    def llm_failed(*, original: str) -> str:
        return _t(
            ru=(
                '❌ Отменить "Другое"\n\n'
                f'Твой текст: "{original}"\n\n'
                "⚠️ Не получилось обработать автоматически — проверь и подтверди."
            ),
            uz=(
                '❌ "Boshqa" ni bekor qilish\n\n'
                f'Matningiz: "{original}"\n\n'
                "⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang."
            ),
        )

    @staticmethod
    def btn_save() -> str:
        return _t(ru="✅ Сохранить", uz="✅ Saqlash")

    @staticmethod
    def btn_edit() -> str:
        return _t(ru="✏️ Исправить", uz="✏️ To'g'irlash")

    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")


__all__ = [
    "OtherCancelTemplates",
    "OtherFlowTemplates",
    "SubOtherTemplates",
    "TrackCMainLineTemplates",
]
