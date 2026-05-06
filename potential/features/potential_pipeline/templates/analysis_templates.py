"""Bilingual templates for Track B (analyses + treatment).

Phase S14 §7.6 + Rule 10 — main-card track-line uses the Y-format:

    {icon} <b>{stage}</b> {date}
    «{short}»                       ← only when the closing event has LLM short_*
    <blockquote expandable>{full_*}</blockquote>  ← appended by main_card

Stage labels per substage:
    appointment        → 🧪 Анализы          (active or no_show closed)
    doctor_1st_waiting → 🥼 1-й врач         (active, post-submit pre-verdict)
    treatment (active) → 🤒 Лечение          (TREATMENT_ACTIVE, with short)
    doctor_1st         → ✅/❌ 1-й врач      (CLOSED_* with verdict)
    treatment (closed) → ❌ Лечение          (CLOSED_NEGATIVE not_treated)

Stage labels per substage (donor path — Phase S15c1):
    doctor_2nd_waiting → 🥼🥼 2-й врач      (WAITING_DONOR_VERDICT, sur+donor)
    doctor_2nd         → ✅/❌ 2-й врач      (CLOSED_SUCCESS sur+donor, ok or rejected)

Trainee-supplied data (`short`) is HTML-escaped at the boundary in the
line builder — these template methods receive already-escaped values.
"""

from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _t

# -----------------------------------------------------------------------------
# Main-card Track B status lines (Y-format per S14 Rule 10)
# -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class AnalysisMainLineTemplates:
    """Y-format track-line strings per Track B main-card state (S14 §7.6)."""

    # ---- ANALYSIS_ACTIVE ----

    @staticmethod
    def track_b_appointment(*, day_month: str) -> str:
        """Active analysis appointment (in-time OR overdue — same icon/format)."""
        return _t(
            ru=f"🧪 <b>Анализы</b> {day_month}",
            uz=f"🧪 <b>Tahlillar</b> {day_month}",
        )

    @staticmethod
    def track_b_doctor_1st_waiting(*, day_month: str) -> str:
        """Submitted, waiting for 1st doctor's verdict."""
        return _t(
            ru=f"🥼 <b>1-й врач</b> {day_month}",
            uz=f"🥼 <b>1-shifokor</b> {day_month}",
        )

    # ---- TREATMENT_ACTIVE ----

    @staticmethod
    def track_b_treatment_active(*, day_month: str, short: str) -> str:
        """Active treatment cycle — `«short»` on next line (already escaped)."""
        if short:
            return _t(
                ru=f"🤒 <b>Лечение</b> {day_month}\n«{short}»",
                uz=f"🤒 <b>Davolash</b> {day_month}\n«{short}»",
            )
        return _t(
            ru=f"🤒 <b>Лечение</b> {day_month}",
            uz=f"🤒 <b>Davolash</b> {day_month}",
        )

    # ---- CLOSED_SUCCESS ----

    @staticmethod
    def track_b_closed_doctor_1st_ok(*, day_month: str) -> str:
        """1st doctor approved — date = `closed_at`."""
        return _t(
            ru=f"✅ <b>1-й врач</b> {day_month}",
            uz=f"✅ <b>1-shifokor</b> {day_month}",
        )

    # ---- WAITING_DONOR_VERDICT (sur+donor) ----

    @staticmethod
    def track_b_doctor_2nd_waiting(*, day_month: str) -> str:
        return _t(
            ru=f"🥼🥼 <b>2-й врач</b> {day_month}",
            uz=f"🥼🥼 <b>2-shifokor</b> {day_month}",
        )

    @staticmethod
    def track_b_closed_doctor_2nd_ok(*, day_month: str) -> str:
        return _t(
            ru=f"✅ <b>2-й врач</b> {day_month}",
            uz=f"✅ <b>2-shifokor</b> {day_month}",
        )

    @staticmethod
    def track_b_closed_doctor_2nd_rejected(*, day_month: str, short: str) -> str:
        return _t(
            ru=f"❌ <b>2-й врач</b> {day_month}\n«{short}»",
            uz=f"❌ <b>2-shifokor</b> {day_month}\n«{short}»",
        )

    # ---- CLOSED_NEGATIVE ----

    @staticmethod
    def track_b_closed_appointment_no_show(*, day_month: str, short: str) -> str:
        """No-show on appointment — `❌` + short on next line (already escaped)."""
        return _t(
            ru=f"❌ <b>Анализы</b> {day_month}\n«{short}»",
            uz=f"❌ <b>Tahlillar</b> {day_month}\n«{short}»",
        )

    @staticmethod
    def track_b_closed_doctor_1st_rejected(*, day_month: str, short: str) -> str:
        """1st doctor rejected — `❌` + short on next line (already escaped)."""
        return _t(
            ru=f"❌ <b>1-й врач</b> {day_month}\n«{short}»",
            uz=f"❌ <b>1-shifokor</b> {day_month}\n«{short}»",
        )

    @staticmethod
    def track_b_closed_treatment_failed(*, day_month: str, short: str) -> str:
        """Treatment cancelled/failed — short on next line."""
        return _t(
            ru=f"❌ <b>Лечение</b> {day_month}\n«{short}»",
            uz=f"❌ <b>Davolash</b> {day_month}\n«{short}»",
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
        # Phase S14 §7.7 Rule 6: relabeled `[✅ Пришла]` → `[✅ Сдала]`.
        # Underlying action (WAITING_ARRIVED) unchanged — Phase 9 wires
        # this to a DatePicker for the result-expected date.
        return _t(ru="✅ Сдала", uz="✅ Topshirgan")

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

    @staticmethod
    def picker_title_result_date() -> str:
        return _t(
            ru="🧪 Сдала анализы\nКогда ждём результат?",
            uz="🧪 Tahlillar topshirdi\nNatijani qachon kutamiz?",
        )

    @staticmethod
    def picker_title_reschedule_with_preview(preview: str) -> str:
        return _t(
            ru=f"🧪 Перенести анализы: «{preview}»\nНовая дата:",
            uz=f"🧪 Tahlillarni ko'chirish: «{preview}»\nYangi sana:",
        )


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
        # Phase S14 §7.7 Rule 6: relabeled `[✅ Всё ок]` → `[✅ Подходит]`
        # — clearer per-doctor semantic (the analyses verdict is "fits/doesn't fit"
        # rather than "everything's fine").
        return _t(ru="✅ Подходит", uz="✅ Mos")

    @staticmethod
    def btn_verdict_treatment() -> str:
        return _t(ru="🤒 Лечение", uz="🤒 Davolash")

    @staticmethod
    def btn_verdict_rejected() -> str:
        # Phase S14 §7.7 Rule 6: relabeled `[🔴 Не подходит]` → `[❌ Не подошла]`
        # — uniform `❌` icon for negative actions across sub-cards.
        return _t(ru="❌ Не подошла", uz="❌ Mos emas")

    @staticmethod
    def btn_reschedule() -> str:
        # Phase S14 §7.7 Rule 6: new `[📅 Перенести]` button on the result
        # sub-card — reschedules the result-expected date when the lab is
        # delayed. Compound LLM+DatePicker flow per Rule 11, Phase 10.3.
        return _t(ru="📅 Перенести", uz="📅 Ko'chirish")

    @staticmethod
    def btn_cancel_step() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")

    @staticmethod
    def picker_title_reschedule_with_preview(preview: str) -> str:
        return _t(
            ru=f"🧪 Перенести результат: «{preview}»\nНовая дата:",
            uz=f"🧪 Natijani ko'chirish: «{preview}»\nYangi sana:",
        )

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
    def btn_reschedule() -> str:
        return _t(ru="📅 Перенести", uz="📅 Ko'chirish")

    @staticmethod
    def btn_prolong() -> str:
        return _t(ru="📅 Продлить", uz="📅 Uzaytirish")

    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="❌ Не лечилась", uz="❌ Davolanmagan")

    @staticmethod
    def btn_cancel_step() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")

    @staticmethod
    def picker_title_reschedule_with_preview(preview: str) -> str:
        return _t(
            ru=f"🤒 Перенести лечение: «{preview}»\nНовая дата:",
            uz=f"🤒 Davolanishni ko'chirish: «{preview}»\nYangi sana:",
        )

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


# -----------------------------------------------------------------------------
# Phase S15c1 — sub_donor_verdict body + button labels
# -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SubDonorVerdictTemplates:
    @staticmethod
    def body(*, day_month: str) -> str:
        return _t(
            ru=f"🥼🥼 <b>2-й врач</b> {day_month}",
            uz=f"🥼🥼 <b>2-shifokor</b> {day_month}",
        )

    @staticmethod
    def btn_donor_ok() -> str:
        return _t(ru="✅ Подходит", uz="✅ Mos")

    @staticmethod
    def btn_donor_rejected() -> str:
        return _t(ru="❌ Не подходит", uz="❌ Mos emas")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")


# -----------------------------------------------------------------------------
# Phase S15b — program-choice screen
# -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ProgramChoiceTemplates:
    """Phase S15b §1.4 — 2-button program-choice screen."""

    @staticmethod
    def screen_title() -> str:
        return _t(
            ru="Выбери программу:",
            uz="Dasturni tanla:",
        )

    @staticmethod
    def btn_surrogate() -> str:
        return _t(
            ru="👶 Сурмама",
            uz="👶 Surrogat ona",
        )

    @staticmethod
    def btn_surrogate_donor() -> str:
        return _t(
            ru="🥚 Сурмама + донор",
            uz="🥚 Surrogat ona + donor",
        )

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")


# -----------------------------------------------------------------------------
# Phase S15c2 — donor verdict handler templates
# -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class DonorVerdictOkTemplates:
    """[✅ Подходит] → DatePicker flow strings."""

    @staticmethod
    def picker_title() -> str:
        return _t(
            ru="Выбери дату ответа 2-го врача:",
            uz="2-shifokor javob beradigan sanani tanlang:",
        )

    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")


@dataclass(frozen=True, slots=True)
class DonorVerdictRejectedTemplates:
    """[❌ Не подходит] → LLM text-input flow strings."""

    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")
