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
from potential.common.hints import HintRule, HintTable


@dataclass(frozen=True, slots=True)
class PeriodMainLineTemplates:
    """Y-format track-line string per Track A main-card state (S14 §7.6)."""

    @staticmethod
    def waiting_active(*, day_month: str) -> str:
        """Active period waiting (in-time OR overdue — same icon/format)."""
        return _t(
            ru=f"🌙 <b>Месячные</b> {day_month}",
            uz=f"🌙 <b>Oylik</b> {day_month}",
        )

    @staticmethod
    def coke_active(*, day_month: str) -> str:
        """Active coke cycle — date is the cycle's expected end day."""
        return _t(
            ru=f"💊 <b>Коки</b> {day_month}",
            uz=f"💊 <b>Koki</b> {day_month}",
        )

    @staticmethod
    def coke_closed_success(*, day_month: str) -> str:
        """Coke cycle finished successfully — date = closed_at."""
        return _t(
            ru=f"✅ <b>Коки</b> {day_month}",
            uz=f"✅ <b>Koki</b> {day_month}",
        )

    @staticmethod
    def coke_closed_negative(*, day_month: str, short: str) -> str:
        """Coke cycle stopped early — `❌` + short on next line.

        `short` is already HTML-escaped by the line builder.
        """
        return _t(
            ru=f"❌ <b>Коки</b> {day_month}\n«{short}»",
            uz=f"❌ <b>Koki</b> {day_month}\n«{short}»",
        )

    @staticmethod
    def period_closed_negative(*, day_month: str, short: str) -> str:
        """Period waiting cancelled — same shape as coke_closed_negative."""
        return _t(
            ru=f"❌ <b>Месячные</b> {day_month}\n«{short}»",
            uz=f"❌ <b>Oylik</b> {day_month}\n«{short}»",
        )


# --- Sub-card "Ждём месячные" hint table ---


WAITING_HINTS_RU: HintTable = (
    HintRule(predicate=lambda d: d >= 3, template="💡 Осталось {n} дней"),
    HintRule(predicate=lambda d: 1 <= d <= 2, template="⏰ Осталось {n} дня"),
    HintRule(predicate=lambda d: d == 0, template="⏰ Сегодня ожидаем"),
    HintRule(
        predicate=lambda d: -3 <= d <= -1,
        template="⚠️ Задерживается на {n} дней — уточни",
    ),
    HintRule(
        predicate=lambda d: d <= -4,
        template="🔴 Задержка {n} дней — что-то не так",
    ),
)

WAITING_HINTS_UZ: HintTable = (
    HintRule(predicate=lambda d: d >= 3, template="💡 {n} kun qoldi"),
    HintRule(predicate=lambda d: 1 <= d <= 2, template="⏰ {n} kun qoldi"),
    HintRule(predicate=lambda d: d == 0, template="⏰ Bugun kutmoqdamiz"),
    HintRule(
        predicate=lambda d: -3 <= d <= -1,
        template="⚠️ {n} kun kechikmoqda — aniqlang",
    ),
    HintRule(
        predicate=lambda d: d <= -4,
        template="🔴 Kechikish {n} kun — nimadir noto'g'ri",
    ),
)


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
    def btn_start_coke() -> str:
        return _t(ru="💊 Пьёт коки", uz="💊 Kokini ichmoqda")

    @staticmethod
    def btn_reschedule() -> str:
        return _t(ru="📅 Перенести", uz="📅 Ko'chirish")

    @staticmethod
    def btn_cancel_action() -> str:
        return _t(ru="❌ Отменить", uz="❌ Bekor qilish")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    @staticmethod
    def btn_cancel_step() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")


# --- Sub-card "Пьёт коки" hint table ---


COKE_HINTS_RU: HintTable = (
    HintRule(predicate=lambda d: 1 <= d <= 20, template="💡 День {n} из 21"),
    HintRule(predicate=lambda d: d == 21, template="✅ Сегодня последний день"),
    HintRule(predicate=lambda d: d >= 22, template="🔴 Курс закончился — подтверди"),
)

COKE_HINTS_UZ: HintTable = (
    HintRule(predicate=lambda d: 1 <= d <= 20, template="💡 {n}/21 kun"),
    HintRule(predicate=lambda d: d == 21, template="✅ Bugun oxirgi kun"),
    HintRule(predicate=lambda d: d >= 22, template="🔴 Kurs tugagan — tasdiqlang"),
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
        return _t(ru="✅ Закончила курс", uz="✅ Kursni tugatdi")

    @staticmethod
    def btn_stop() -> str:
        return _t(ru="❌ Перестала пить", uz="❌ Ichishni to'xtatdi")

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
