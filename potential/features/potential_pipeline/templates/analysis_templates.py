"""Bilingual templates + HintTables for Track B (analyses + treatment) -- Phase S5."""

from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _t
from potential.common.hints import HintRule, HintTable

# -----------------------------------------------------------------------------
# Main-card Track B status lines (main-card.md "Все состояния трека Б")
# -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class AnalysisMainLineTemplates:
    """Formatted string per Track B main-card state."""

    @staticmethod
    def analyses_not_scheduled() -> str:
        return _t(ru="🧪 Анализы — не назначено", uz="🧪 Tahlillar — tayinlanmagan")

    @staticmethod
    def analyses_appointed_in_time(appointment_iso: str) -> str:
        return _t(
            ru=f"🧪 Придёт на анализы {appointment_iso}",
            uz=f"🧪 Tahlilga keladi {appointment_iso}",
        )

    @staticmethod
    def analyses_appointed_overdue(appointment_iso: str) -> str:
        return _t(
            ru=f"🧪 Должна была прийти {appointment_iso} — не пришла?",
            uz=f"🧪 {appointment_iso} kelishi kerak edi — kelmadimi?",
        )

    @staticmethod
    def retake_appointed_in_time(appointment_iso: str) -> str:
        return _t(
            ru=f"🧪 Придёт на пересдачу {appointment_iso}",
            uz=f"🧪 Qayta topshirishga keladi {appointment_iso}",
        )

    @staticmethod
    def retake_appointed_overdue(appointment_iso: str) -> str:
        return _t(
            ru=f"🧪 Должна была пересдать {appointment_iso} — не пришла?",
            uz=f"🧪 {appointment_iso} qayta topshirishi kerak edi — kelmadimi?",
        )

    @staticmethod
    def analyses_submitted_wait_result(submitted_iso: str) -> str:
        return _t(
            ru=f"🧪 Сдала анализы {submitted_iso}, ждём результат",
            uz=f"🧪 Tahlil topshirgan {submitted_iso}, natija kutilmoqda",
        )

    @staticmethod
    def analyses_submitted_overdue(submitted_iso: str, days: int) -> str:
        return _t(
            ru=f"🧪 Сдала {submitted_iso}, {days} дней без результата",
            uz=f"🧪 Topshirgan {submitted_iso}, {days} kun natija yo'q",
        )

    @staticmethod
    def retake_submitted_wait_result(submitted_iso: str) -> str:
        return _t(
            ru=f"🧪 Пересдала анализы {submitted_iso}, ждём результат",
            uz=f"🧪 Qayta topshirgan {submitted_iso}, natija kutilmoqda",
        )

    @staticmethod
    def retake_submitted_overdue(submitted_iso: str, days: int) -> str:
        return _t(
            ru=f"🧪 Пересдала {submitted_iso}, {days} дней без результата",
            uz=f"🧪 Qayta topshirgan {submitted_iso}, {days} kun natija yo'q",
        )

    @staticmethod
    def treatment_in_time(end_iso: str, *, short: str = "") -> str:
        """S13 §3.1: prefixes `«{short}» · ` when short is non-empty."""
        prefix_ru = f"«{short}» · " if short else ""
        prefix_uz = f"«{short}» · " if short else ""
        return _t(
            ru=f"🤒 {prefix_ru}Лечится до {end_iso}",
            uz=f"🤒 {prefix_uz}Davolanmoqda {end_iso} gacha",
        )

    @staticmethod
    def treatment_overdue(end_iso: str, *, short: str = "") -> str:
        prefix_ru = f"«{short}» · " if short else ""
        prefix_uz = f"«{short}» · " if short else ""
        return _t(
            ru=f"🤒 {prefix_ru}Лечение до {end_iso} — срок прошёл",
            uz=f"🤒 {prefix_uz}Davolanish {end_iso} gacha — muddat o'tgan",
        )

    # Closed states (1-2 lines, ❌ / ✅ / 🔴 markers per main-card.md)

    @staticmethod
    def closed_analyses_ok(submitted_iso: str) -> str:
        return _t(
            ru=f"🧪✅ Анализы сданы {submitted_iso} — всё ок",
            uz=f"🧪✅ Tahlillar topshirildi {submitted_iso} — hammasi yaxshi",
        )

    @staticmethod
    def closed_analyses_no_show(appointment_iso: str, reason_truncated: str) -> str:
        """S13 §3.1: `«{short}»` quote replaces the legacy `Причина:` line."""
        return _t(
            ru=f"🧪❌ Не пришла на анализы {appointment_iso} · «{reason_truncated}»",
            uz=f"🧪❌ Tahlilga kelmadi {appointment_iso} · «{reason_truncated}»",
        )

    @staticmethod
    def closed_treatment_failed(end_iso: str, reason_truncated: str) -> str:
        return _t(
            ru=f"🤒 Лечилась до {end_iso} (не прошла) · «{reason_truncated}»",
            uz=f"🤒 Davolangan {end_iso} gacha (o'tmadi) · «{reason_truncated}»",
        )

    @staticmethod
    def rejected_by_doctor(date_iso: str, reason_truncated: str) -> str:
        return _t(
            ru=f"🔴 Не подходит по анализам {date_iso} · «{reason_truncated}»",
            uz=f"🔴 Tahlillar bo'yicha mos emas {date_iso} · «{reason_truncated}»",
        )


# -----------------------------------------------------------------------------
# Hint tables (dynamic suggestions on sub-cards)
# -----------------------------------------------------------------------------


# Sub-analyses-waiting (appointment, before submit)
ANALYSES_WAITING_HINTS_RU: HintTable = (
    HintRule(predicate=lambda d: d >= 3, template="💡 Осталось {n} дней до сдачи"),
    HintRule(predicate=lambda d: d == 2, template="💡 Осталось {n} дня до сдачи"),
    HintRule(predicate=lambda d: d == 1, template="💡 Завтра день сдачи"),
    HintRule(predicate=lambda d: d == 0, template="⏰ Сегодня день сдачи"),
    HintRule(predicate=lambda d: d == -1, template="⚠️ Срок прошёл {n} день назад"),
    HintRule(predicate=lambda d: d <= -2, template="⚠️ Срок прошёл {n} дней назад"),
)

ANALYSES_WAITING_HINTS_UZ: HintTable = (
    HintRule(predicate=lambda d: d >= 3, template="💡 Topshirishga {n} kun qoldi"),
    HintRule(predicate=lambda d: d == 2, template="💡 Topshirishga {n} kun qoldi"),
    HintRule(predicate=lambda d: d == 1, template="💡 Ertaga topshirish kuni"),
    HintRule(predicate=lambda d: d == 0, template="⏰ Bugun topshirish kuni"),
    HintRule(predicate=lambda d: d == -1, template="⚠️ Muddat {n} kun oldin o'tgan"),
    HintRule(predicate=lambda d: d <= -2, template="⚠️ Muddat {n} kun oldin o'tgan"),
)


# Sub-analyses-result (submitted, awaiting verdict)
# Predicate input: days since submitted (positive = days passed)
ANALYSES_RESULT_HINTS_RU: HintTable = (
    HintRule(predicate=lambda d: 0 <= d <= 2, template="💡 Обычный срок — 2-3 дня"),
    HintRule(predicate=lambda d: 3 <= d <= 4, template="⏰ Уже можно узнать результат"),
    HintRule(
        predicate=lambda d: 5 <= d <= 6,
        template="⚠️ {n} дней без результата — обратись в лабораторию",
    ),
    HintRule(
        predicate=lambda d: d >= 7,
        template="🔴 Прошло {n} дней — срочно обратись в лабораторию",
    ),
)

ANALYSES_RESULT_HINTS_UZ: HintTable = (
    HintRule(predicate=lambda d: 0 <= d <= 2, template="💡 Odatdagi muddat — 2-3 kun"),
    HintRule(predicate=lambda d: 3 <= d <= 4, template="⏰ Natijani bilish mumkin"),
    HintRule(
        predicate=lambda d: 5 <= d <= 6,
        template="⚠️ {n} kun natija yo'q — laboratoriyaga murojaat qiling",
    ),
    HintRule(
        predicate=lambda d: d >= 7,
        template="🔴 {n} kun o'tdi — laboratoriyaga shoshilinch murojaat",
    ),
)


# Sub-treatment (treatment cycle active)
# Predicate input: days until end_date (positive = days remaining)
TREATMENT_HINTS_RU: HintTable = (
    HintRule(predicate=lambda d: d >= 3, template="💡 Осталось {n} дней"),
    HintRule(predicate=lambda d: 1 <= d <= 2, template="⏰ Осталось {n} дня"),
    HintRule(predicate=lambda d: d == 0, template="⏰ Сегодня последний день"),
    HintRule(
        predicate=lambda d: -7 <= d <= -1,
        template="⚠️ Лечение закончилось {n} дней назад — что дальше?",
    ),
    HintRule(
        predicate=lambda d: d <= -8,
        template="🔴 Прошло {n} дней — срочно определись",
    ),
)

TREATMENT_HINTS_UZ: HintTable = (
    HintRule(predicate=lambda d: d >= 3, template="💡 {n} kun qoldi"),
    HintRule(predicate=lambda d: 1 <= d <= 2, template="⏰ {n} kun qoldi"),
    HintRule(predicate=lambda d: d == 0, template="⏰ Bugun oxirgi kun"),
    HintRule(
        predicate=lambda d: -7 <= d <= -1,
        template="⚠️ Davolanish {n} kun oldin tugagan — keyin nima?",
    ),
    HintRule(
        predicate=lambda d: d <= -8,
        template="🔴 {n} kun o'tdi — shoshilinch qaror qiling",
    ),
)


# -----------------------------------------------------------------------------
# Sub-analyses-waiting (after appointment, before submit)
# -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SubAnalysesWaitingTemplates:
    @staticmethod
    def picker_title_initial() -> str:
        return _t(
            ru="🧪 Назначить анализы\nВ какой день она придёт?",
            uz="🧪 Tahlillarni tayinlash\nQaysi kunda keladi?",
        )

    @staticmethod
    def picker_title_retake() -> str:
        return _t(
            ru="🧪 Пересдача анализов\nВ какой день она придёт?",
            uz="🧪 Tahlillarni qayta topshirish\nQaysi kunda keladi?",
        )

    @staticmethod
    def picker_title_reschedule() -> str:
        return _t(
            ru="🧪 Перенести анализы\nВ какой новый день она придёт?",
            uz="🧪 Tahlillarni ko'chirish\nYangi kunda qachon keladi?",
        )

    @staticmethod
    def header(*, appointment_iso: str, is_retake: bool) -> str:
        if is_retake:
            return _t(
                ru=f"🧪 Статус: придёт на пересдачу {appointment_iso}",
                uz=f"🧪 Holat: qayta topshirishga keladi {appointment_iso}",
            )
        return _t(
            ru=f"🧪 Статус: придёт на анализы {appointment_iso}",
            uz=f"🧪 Holat: tahlilga keladi {appointment_iso}",
        )

    @staticmethod
    def header_with_extension(
        *,
        appointment_iso: str,
        count_word: str,
        is_retake: bool,
    ) -> str:
        if is_retake:
            return _t(
                ru=(
                    f"🧪 Статус: придёт на пересдачу {appointment_iso}\n"
                    f"(перенесено {count_word})"
                ),
                uz=(
                    f"🧪 Holat: qayta topshirishga keladi {appointment_iso}\n"
                    f"(ko'chirildi {count_word})"
                ),
            )
        return _t(
            ru=(
                f"🧪 Статус: придёт на анализы {appointment_iso}\n"
                f"(перенесено {count_word})"
            ),
            uz=(
                f"🧪 Holat: tahlilga keladi {appointment_iso}\n"
                f"(ko'chirildi {count_word})"
            ),
        )

    @staticmethod
    def btn_arrived() -> str:
        return _t(ru="✅ Пришла", uz="✅ Keldi")

    @staticmethod
    def btn_reschedule() -> str:
        return _t(ru="📅 Перенести", uz="📅 Ko'chirish")

    @staticmethod
    def btn_no_show() -> str:
        return _t(ru="❌ Не пришла", uz="❌ Kelmadi")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    @staticmethod
    def btn_cancel_step() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")


# -----------------------------------------------------------------------------
# Sub-analyses-result (submitted, awaiting doctor verdict)
# -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SubAnalysesResultTemplates:
    @staticmethod
    def header_submitted(*, submitted_iso: str, is_retake: bool) -> str:
        if is_retake:
            return _t(
                ru=f"🧪 Пересдала анализы {submitted_iso}",
                uz=f"🧪 Qayta topshirgan {submitted_iso}",
            )
        return _t(
            ru=f"🧪 Анализы: сдала {submitted_iso}",
            uz=f"🧪 Tahlillar: topshirgan {submitted_iso}",
        )

    @staticmethod
    def btn_verdict_ok() -> str:
        return _t(ru="✅ Всё ок", uz="✅ Hammasi yaxshi")

    @staticmethod
    def btn_verdict_treatment() -> str:
        return _t(ru="🤒 Лечение", uz="🤒 Davolash")

    @staticmethod
    def btn_verdict_rejected() -> str:
        return _t(ru="🔴 Не подходит", uz="🔴 Mos emas")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")


# -----------------------------------------------------------------------------
# Sub-treatment (treatment cycle active)
# -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SubTreatmentTemplates:
    @staticmethod
    def header(*, end_iso: str, description: str) -> str:
        return _t(
            ru=f'🤒 Лечится до {end_iso}\n"{description}"',
            uz=f'🤒 Davolanmoqda {end_iso} gacha\n"{description}"',
        )

    @staticmethod
    def header_with_extension(
        *,
        end_iso: str,
        description: str,
        count_word: str,
    ) -> str:
        return _t(
            ru=f'🤒 Лечится до {end_iso} (продлено {count_word})\n"{description}"',
            uz=(
                f"🤒 Davolanmoqda {end_iso} gacha (uzaytirildi {count_word})\n"
                f'"{description}"'
            ),
        )

    @staticmethod
    def picker_title_retake() -> str:
        return _t(
            ru="🧪 Пересдача после лечения\nВ какой день она придёт?",
            uz="🧪 Davolanishdan keyin qayta topshirish\nQaysi kunda keladi?",
        )

    @staticmethod
    def picker_title_prolong_end_date(description_preview: str) -> str:
        return _t(
            ru=(
                f"🤒 Продлить лечение\n"
                f'Текущее: "{description_preview}"\n\n'
                f"До какой новой даты?"
            ),
            uz=(
                f"🤒 Davolanishni uzaytirish\n"
                f'Hozir: "{description_preview}"\n\n'
                f"Yangi qaysi kungacha?"
            ),
        )

    @staticmethod
    def btn_retake() -> str:
        return _t(ru="🧪 Пересдача", uz="🧪 Qayta topshirish")

    @staticmethod
    def btn_prolong() -> str:
        return _t(ru="📅 Продлить", uz="📅 Uzaytirish")

    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="❌ Не лечилась", uz="❌ Davolanmagan")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    @staticmethod
    def truncation_hint() -> str:
        """Shown when treatment description has been truncated for display."""
        return _t(
            ru="\n... (полная история в [📜 История])",
            uz="\n... (to'liq tarix [📜 Tarix] da)",
        )


# -----------------------------------------------------------------------------
# S13 sub-scope C — TreatmentProlong 2-button picker
# -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class TreatmentProlongChoiceTemplates:
    """Phase S13 sub-scope C — intermediate choice screen for [📅 Продлить].

    Trainee picks between date-only path (reuse previous event's text) and
    clarify path (full compound flow with new text + new end date).
    """

    @staticmethod
    def screen_title() -> str:
        return _t(
            ru="🤒 Продлить лечение\n\nВыбери способ:",
            uz="🤒 Davolashni uzaytirish\n\nUsulni tanlang:",
        )

    @staticmethod
    def btn_date_only() -> str:
        return _t(ru="📅 Только дата", uz="📅 Faqat sana")

    @staticmethod
    def btn_clarify() -> str:
        return _t(ru="📝 Уточнить", uz="📝 Aniqlashtirish")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")


# -----------------------------------------------------------------------------
# Analyses cancel flow (no_show)
# -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class AnalysesCancelTemplates:
    @staticmethod
    def prompt() -> str:
        return _t(
            ru="❌ Не пришла на анализы\n\nНапиши причину",
            uz="❌ Tahlilga kelmadi\n\nSababini yozing",
        )

    @staticmethod
    def confirm(*, original: str, normalized: str) -> str:
        return _t(
            ru=(
                "❌ Не пришла на анализы\n\n"
                f"Ты написала: {original}\n"
                f"Исправил: {normalized}\n\n"
                "Так правильно?"
            ),
            uz=(
                "❌ Tahlilga kelmadi\n\n"
                f"Yozdingiz: {original}\n"
                f"To'g'irladim: {normalized}\n\n"
                "Shunday to'g'rimi?"
            ),
        )

    @staticmethod
    def llm_failed(*, original: str) -> str:
        return _t(
            ru=(
                "❌ Не пришла на анализы\n\n"
                f'Твой текст: "{original}"\n\n'
                "⚠️ Не получилось обработать автоматически — проверь и подтверди."
            ),
            uz=(
                "❌ Tahlilga kelmadi\n\n"
                f'Matningiz: "{original}"\n\n'
                "⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang."
            ),
        )

    @staticmethod
    def manual_prompt() -> str:
        return _t(
            ru="❌ Не пришла на анализы\n\nНапиши своими словами как правильно",
            uz="❌ Tahlilga kelmadi\n\nO'z so'zlaringiz bilan to'g'ri yozing",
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


# -----------------------------------------------------------------------------
# Verdict-treatment flow (compound: text description -> end_date picker)
# -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class VerdictTreatmentTemplates:
    @staticmethod
    def prompt_description() -> str:
        return _t(
            ru="🤒 Лечение\n\nЧто лечим? Напиши что сказал врач",
            uz="🤒 Davolash\n\nNimani davolaymiz? Shifokor aytganini yozing",
        )

    @staticmethod
    def confirm_description(*, original: str, normalized: str) -> str:
        return _t(
            ru=(
                "🤒 Лечение\n\n"
                f"Ты написала: {original}\n"
                f"Исправил: {normalized}\n\n"
                "Так правильно?"
            ),
            uz=(
                "🤒 Davolash\n\n"
                f"Yozdingiz: {original}\n"
                f"To'g'irladim: {normalized}\n\n"
                "Shunday to'g'rimi?"
            ),
        )

    @staticmethod
    def llm_failed_description(*, original: str) -> str:
        return _t(
            ru=(
                "🤒 Лечение\n\n"
                f'Твой текст: "{original}"\n\n'
                "⚠️ Не получилось обработать автоматически — проверь и подтверди."
            ),
            uz=(
                "🤒 Davolash\n\n"
                f'Matningiz: "{original}"\n\n'
                "⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang."
            ),
        )

    @staticmethod
    def manual_description() -> str:
        return _t(
            ru="🤒 Лечение\n\nНапиши своими словами как правильно",
            uz="🤒 Davolash\n\nO'z so'zlaringiz bilan to'g'ri yozing",
        )

    @staticmethod
    def picker_title_end_date(description_preview: str) -> str:
        return _t(
            ru=f'🤒 Лечение: "{description_preview}"\n\nДо какой даты лечится?',
            uz=f'🤒 Davolash: "{description_preview}"\n\nQaysi kungacha davolanadi?',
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
    def btn_cancel_picker() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")


# -----------------------------------------------------------------------------
# Verdict-rejected flow (single text input -> 2-event txn)
# -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class VerdictRejectedTemplates:
    @staticmethod
    def prompt() -> str:
        return _t(
            ru="🔴 Не подходит\n\nЧто сказал врач? Напиши причину",
            uz="🔴 Mos emas\n\nShifokor nima dedi? Sababini yozing",
        )

    @staticmethod
    def confirm(*, original: str, normalized: str) -> str:
        return _t(
            ru=(
                "🔴 Не подходит\n\n"
                f"Ты написала: {original}\n"
                f"Исправил: {normalized}\n\n"
                "Так правильно?"
            ),
            uz=(
                "🔴 Mos emas\n\n"
                f"Yozdingiz: {original}\n"
                f"To'g'irladim: {normalized}\n\n"
                "Shunday to'g'rimi?"
            ),
        )

    @staticmethod
    def llm_failed(*, original: str) -> str:
        return _t(
            ru=(
                "🔴 Не подходит\n\n"
                f'Твой текст: "{original}"\n\n'
                "⚠️ Не получилось обработать автоматически — проверь и подтверди."
            ),
            uz=(
                "🔴 Mos emas\n\n"
                f'Matningiz: "{original}"\n\n'
                "⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang."
            ),
        )

    @staticmethod
    def manual_prompt() -> str:
        return _t(
            ru="🔴 Не подходит\n\nНапиши своими словами как правильно",
            uz="🔴 Mos emas\n\nO'z so'zlaringiz bilan to'g'ri yozing",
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


# -----------------------------------------------------------------------------
# Treatment-prolong flow (compound: addition text -> new end_date)
# -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class TreatmentProlongTemplates:
    @staticmethod
    def prompt_addition(current_description: str) -> str:
        return _t(
            ru=(
                "🤒 Продлить лечение\n\n"
                f'Сейчас: "{current_description}"\n\n'
                "Что добавляем?"
            ),
            uz=(
                "🤒 Davolanishni uzaytirish\n\n"
                f'Hozir: "{current_description}"\n\n'
                "Nima qo'shamiz?"
            ),
        )

    @staticmethod
    def confirm_addition(*, original: str, normalized: str) -> str:
        return _t(
            ru=(
                "🤒 Продлить лечение\n\n"
                f"Ты написала: {original}\n"
                f"Исправил: {normalized}\n\n"
                "Так правильно?"
            ),
            uz=(
                "🤒 Davolanishni uzaytirish\n\n"
                f"Yozdingiz: {original}\n"
                f"To'g'irladim: {normalized}\n\n"
                "Shunday to'g'rimi?"
            ),
        )

    @staticmethod
    def llm_failed(*, original: str) -> str:
        return _t(
            ru=(
                "🤒 Продлить лечение\n\n"
                f'Твой текст: "{original}"\n\n'
                "⚠️ Не получилось обработать автоматически — проверь и подтверди."
            ),
            uz=(
                "🤒 Davolanishni uzaytirish\n\n"
                f'Matningiz: "{original}"\n\n'
                "⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang."
            ),
        )

    @staticmethod
    def manual_prompt() -> str:
        return _t(
            ru="🤒 Продлить лечение\n\nНапиши своими словами как правильно",
            uz="🤒 Davolanishni uzaytirish\n\nO'z so'zlaringiz bilan to'g'ri yozing",
        )

    @staticmethod
    def picker_title_new_end(preview: str) -> str:
        return _t(
            ru=f'🤒 Продлить лечение\nДополнение: "{preview}"\n\nДо какой новой даты?',
            uz=(
                f"🤒 Davolanishni uzaytirish\n"
                f'Qo\'shimcha: "{preview}"\n\nYangi qaysi kungacha?'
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

    @staticmethod
    def btn_cancel_picker() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")


# -----------------------------------------------------------------------------
# Treatment-cancel flow (not_treated)
# -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class TreatmentCancelTemplates:
    @staticmethod
    def prompt() -> str:
        return _t(
            ru="❌ Не лечилась\n\nНапиши причину",
            uz="❌ Davolanmagan\n\nSababini yozing",
        )

    @staticmethod
    def confirm(*, original: str, normalized: str) -> str:
        return _t(
            ru=(
                "❌ Не лечилась\n\n"
                f"Ты написала: {original}\n"
                f"Исправил: {normalized}\n\n"
                "Так правильно?"
            ),
            uz=(
                "❌ Davolanmagan\n\n"
                f"Yozdingiz: {original}\n"
                f"To'g'irladim: {normalized}\n\n"
                "Shunday to'g'rimi?"
            ),
        )

    @staticmethod
    def llm_failed(*, original: str) -> str:
        return _t(
            ru=(
                "❌ Не лечилась\n\n"
                f'Твой текст: "{original}"\n\n'
                "⚠️ Не получилось обработать автоматически — проверь и подтверди."
            ),
            uz=(
                "❌ Davolanmagan\n\n"
                f'Matningiz: "{original}"\n\n'
                "⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang."
            ),
        )

    @staticmethod
    def manual_prompt() -> str:
        return _t(
            ru="❌ Не лечилась\n\nНапиши своими словами как правильно",
            uz="❌ Davolanmagan\n\nO'z so'zlaringiz bilan to'g'ri yozing",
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


# -----------------------------------------------------------------------------
# Mode 3 banner + restricted-keyboard buttons (rendered inside MainCard)
# -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class RejectedBannerTemplates:
    @staticmethod
    def banner(*, rejection_date: str, reason_truncated: str) -> str:
        return _t(
            ru=(
                f'🔴 Не подходит\nПричина: "{reason_truncated}"\nДата: {rejection_date}'
            ),
            uz=(f'🔴 Mos emas\nSababi: "{reason_truncated}"\nSana: {rejection_date}'),
        )
