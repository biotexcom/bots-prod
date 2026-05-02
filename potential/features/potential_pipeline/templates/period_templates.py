"""Bilingual templates + HintTables for Track A (period + coke)."""

from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _t
from potential.common.hints import HintRule, HintTable


@dataclass(frozen=True, slots=True)
class PeriodMainLineTemplates:
    """Formatted string per Track A main-card state (main-card.md table)."""

    @staticmethod
    def empty() -> str:
        return _t(ru="⏳ Цикл/Коки — не назначено", uz="⏳ Sikl/Koki — tayinlanmagan")

    @staticmethod
    def waiting_in_time(*, expected_iso: str) -> str:
        return _t(
            ru=f"⏳ Ждём месячные до {expected_iso}",
            uz=f"⏳ Oylik kutilmoqda {expected_iso} gacha",
        )

    @staticmethod
    def waiting_overdue(*, overdue_days_word: str, expected_iso: str) -> str:
        return _t(
            ru=f"⏳ Задержка {overdue_days_word} (ждали к {expected_iso})",
            uz=f"⏳ Kechikish {overdue_days_word} ({expected_iso} kutilgan)",
        )

    @staticmethod
    def coke_active(*, day: int) -> str:
        return _t(
            ru=f"💊 Пьёт коки, день {day} из 21",
            uz=f"💊 Kokini ichmoqda, {day}/21 kun",
        )

    @staticmethod
    def coke_overdue(*, expected_end_iso: str) -> str:
        return _t(
            ru=f"💊 Курс окончен {expected_end_iso} — подтверди",
            uz=f"💊 Kurs {expected_end_iso} da tugagan — tasdiqlang",
        )

    @staticmethod
    def closed_success(
        *,
        start_iso: str,
        end_iso: str,
        days_word: str,
    ) -> str:
        return _t(
            ru=f"💊 Пила коки {start_iso}–{end_iso} ({days_word})",
            uz=f"💊 Kokini ichgan {start_iso}–{end_iso} ({days_word})",
        )

    @staticmethod
    def closed_stopped(
        *,
        days_word: str,
        end_day_month: str,
        short: str,
    ) -> str:
        """S13 §3.1: `💊❌ Коки · «{short}»` / `перестала на N-й день, DD месяц`."""
        return _t(
            ru=(
                f"💊❌ Коки · «{short}»\n"
                f"перестала на {days_word} день, {end_day_month}"
            ),
            uz=(
                f"💊❌ Koki · «{short}»\n"
                f"{days_word}-kuni to'xtatgan, {end_day_month}"
            ),
        )

    @staticmethod
    def closed_period_cancelled(
        *,
        cancelled_day_month: str,
        short: str,
    ) -> str:
        """S13 §3.1: `⏳❌ Ждали месячные · «{short}»` / `отменили DD месяц`."""
        return _t(
            ru=(
                f"⏳❌ Ждали месячные · «{short}»\n"
                f"отменили {cancelled_day_month}"
            ),
            uz=(
                f"⏳❌ Oylik kutilgan edi · «{short}»\n"
                f"bekor qilindi {cancelled_day_month}"
            ),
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
