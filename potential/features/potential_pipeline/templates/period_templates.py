"""Bilingual templates for Track A (period + coke).

Phase S14 §7.6 + Rule 1 + Rule 2 — main-card track-line uses the Y-format:

    {icon} <b>{action}</b> {date}
    «{short}»                       ← only when the closed event has LLM short_*
    <blockquote expandable>{full_*}</blockquote>  ← appended by main_card

`action` is the track *name* (Месячные / Коки), never a verb. The icon
encodes status: `🌙` / `💊` for active states, `✅` / `❌` for closed.
The blockquote is appended by the main-card body builder, not here.

Trainee-supplied data (`short_*`) is HTML-escaped at the boundary in the
line builder — these template methods receive already-escaped values.
"""

from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class PeriodWaitingTemplates:
    @staticmethod
    def header(*, expected_iso: str) -> str:
        return _t(
            ru=f"⏳ Ждём месячные до {expected_iso}",
            uz=f"⏳ Oylik kutilmoqda {expected_iso} gacha",
        )

    @staticmethod
    def header_with_extension(*, expected_iso: str, count_word: str) -> str:
        return _t(
            ru=f"⏳ Ждём месячные до {expected_iso} (перенесено {count_word})",
            uz=f"⏳ Oylik kutilmoqda {expected_iso} gacha (ko'chirildi {count_word})",
        )

    @staticmethod
    def picker_title() -> str:
        return _t(
            ru="⏳ Ждём месячные\n\nКогда должны прийти?",
            uz="⏳ Oylik kutilmoqda\n\nQachon kelishi kerak?",
        )

    @staticmethod
    def reschedule_title() -> str:
        return _t(
            ru='⏳ Перенести "ждём месячные"\n\nНовая дата:',
            uz='⏳ "Oylik kutilmoqda" ni ko\'chirish\n\nYangi sana:',
        )

    @staticmethod
    def btn_period_started() -> str:
        # Phase S14 §7.7 Rule 6: relabeled `[💊 Пьёт коки]` → `[✅ Начались]`.
        # The underlying action (WAITING_START_COKE) still transitions to the
        # coke flow; Phase 9 may re-wire to log period-arrival date first.
        return _t(ru="🟢 Начались", uz="🟢 Boshlandi")

    @staticmethod
    def btn_reschedule() -> str:
        return _t(ru="📅 Перенести", uz="📅 Ko'chirish")

    @staticmethod
    def btn_refusal() -> str:
        return _t(ru="❌ Отказ", uz="❌ Rad etish")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    @staticmethod
    def btn_cancel_step() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")

    @staticmethod
    def picker_title_reschedule_with_preview(preview: str) -> str:
        return _t(
            ru=f"⏳ Перенести: «{preview}»\nНовая дата:",
            uz=f"⏳ Ko'chirish: «{preview}»\nYangi sana:",
        )


@dataclass(frozen=True, slots=True)
class CokeActiveTemplates:
    @staticmethod
    def header(*, start_iso: str) -> str:
        return _t(
            ru=f"💊 Пьёт коки с {start_iso}",
            uz=f"💊 Kokini ichmoqda {start_iso} dan",
        )

    @staticmethod
    def picker_title() -> str:
        return _t(
            ru="💊 Начала пить коки\nВ какой день начала?",
            uz="💊 Kokini ichishni boshladi\nQaysi kunda boshladi?",
        )

    @staticmethod
    def btn_finish() -> str:
        return _t(ru="🟢 Готово", uz="🟢 Tayyor")

    @staticmethod
    def btn_stop() -> str:
        return _t(ru="❌ Перестала", uz="❌ To'xtatdi")

    @staticmethod
    def btn_extend() -> str:
        return _t(ru="📅 Продлить", uz="📅 Uzaytirish")

    @staticmethod
    def btn_cancel_step() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")

    @staticmethod
    def picker_title_extend_with_preview(preview: str) -> str:
        return _t(
            ru=f"📅 Продлить коки: «{preview}»\nНовая дата начала:",
            uz=f"📅 Kokini uzaytirish: «{preview}»\nYangi boshlanish sanasi:",
        )

    @staticmethod
    def popup_extend_limit() -> str:
        return _t(
            ru="⚠️ Продлить можно только 1 раз",
            uz="⚠️ Faqat 1 marta uzaytirish mumkin",
        )

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")


# --- Period cancel flow texts ---


@dataclass(frozen=True, slots=True)
class PeriodCancelTemplates:
    @staticmethod
    def prompt() -> str:
        return _t(
            ru='❌ Отменить "ждём месячные"\n\nНапиши причину',
            uz='❌ "Oylik kutilmoqda" ni bekor qilish\n\nSababini yozing',
        )

    @staticmethod
    def confirm(*, original: str, normalized: str) -> str:
        return _t(
            ru=(
                '❌ Отменить "ждём месячные"\n\n'
                f"Ты написала: {original}\n"
                f"Исправил: {normalized}\n\n"
                "Так правильно?"
            ),
            uz=(
                '❌ "Oylik kutilmoqda" ni bekor qilish\n\n'
                f"Yozdingiz: {original}\n"
                f"To'g'irladim: {normalized}\n\n"
                "Shunday to'g'rimi?"
            ),
        )

    @staticmethod
    def llm_failed(*, original: str) -> str:
        return _t(
            ru=(
                '❌ Отменить "ждём месячные"\n\n'
                f'Твой текст: "{original}"\n\n'
                "⚠️ Не получилось обработать автоматически — проверь и подтверди."
            ),
            uz=(
                '❌ "Oylik kutilmoqda" ni bekor qilish\n\n'
                f'Matningiz: "{original}"\n\n'
                "⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang."
            ),
        )

    @staticmethod
    def manual_prompt() -> str:
        return _t(
            ru='❌ Отменить "ждём месячные"\n\nНапиши своими словами как правильно',
            uz=(
                '❌ "Oylik kutilmoqda" ni bekor qilish\n\n'
                "O'z so'zlaringiz bilan to'g'ri yozing"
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


# --- Coke stop flow texts ---


@dataclass(frozen=True, slots=True)
class CokeStopTemplates:
    @staticmethod
    def prompt() -> str:
        return _t(
            ru="❌ Перестала пить коки\n\nНапиши причину",
            uz="❌ Kokini ichishni to'xtatdi\n\nSababini yozing",
        )

    @staticmethod
    def confirm(*, original: str, normalized: str) -> str:
        return _t(
            ru=(
                "❌ Перестала пить коки\n\n"
                f"Ты написала: {original}\n"
                f"Исправил: {normalized}\n\n"
                "Так правильно?"
            ),
            uz=(
                "❌ Kokini ichishni to'xtatdi\n\n"
                f"Yozdingiz: {original}\n"
                f"To'g'irladim: {normalized}\n\n"
                "Shunday to'g'rimi?"
            ),
        )

    @staticmethod
    def llm_failed(*, original: str) -> str:
        return _t(
            ru=(
                "❌ Перестала пить коки\n\n"
                f'Твой текст: "{original}"\n\n'
                "⚠️ Не получилось обработать автоматически — проверь и подтверди."
            ),
            uz=(
                "❌ Kokini ichishni to'xtatdi\n\n"
                f'Matningiz: "{original}"\n\n'
                "⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang."
            ),
        )

    @staticmethod
    def manual_prompt() -> str:
        return _t(
            ru="❌ Перестала пить коки\n\nНапиши своими словами как правильно",
            uz="❌ Kokini ichishni to'xtatdi\n\nO'z so'zlaringiz bilan to'g'ri yozing",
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

    @staticmethod
    def picker_title_stop_with_preview(preview: str) -> str:
        return _t(
            ru=f"❌ Перестала пить: «{preview}»\nКогда прекратила?",
            uz=f"❌ Ichishni to'xtatdi: «{preview}»\nQachon to'xtatdi?",
        )


@dataclass(frozen=True, slots=True)
class PeriodMenuTemplates:
    @staticmethod
    def btn_period_menu() -> str:
        return "🌙💊"

    @staticmethod
    def btn_period() -> str:
        return _t(ru="🌙 Месячные", uz="🌙 Hayz")

    @staticmethod
    def btn_coke() -> str:
        return _t(ru="💊 Коки", uz="💊 Koklar")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")
