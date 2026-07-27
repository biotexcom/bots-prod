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
from enum import StrEnum

from apps.potential.models.analyses_state import Deviation
from libs.core.i18n import _t

# -----------------------------------------------------------------------------
# Main-card Track B status lines (Y-format per S14 Rule 10)
# -----------------------------------------------------------------------------


# -----------------------------------------------------------------------------
# Sub-analyses-waiting (after appointment, before submit)
# -----------------------------------------------------------------------------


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
    def btn_done() -> str:
        return _t(ru="🟢 Готова", uz="🟢 Tayyor")

    @staticmethod
    def btn_prolong() -> str:
        return _t(ru="✏️ Изменить", uz="✏️ O'zgartirish")

    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="❌ Не лечится", uz="❌ Davolanmayapti")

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
        return _t(ru="🟢 Подходит", uz="🟢 Mos keladi")

    @staticmethod
    def btn_donor_rejected() -> str:
        return _t(ru="❌ Не подходит", uz="❌ Mos emas")

    @staticmethod
    def btn_donor_reschedule() -> str:
        return _t(ru="📅 Перенести", uz="📅 Ko'chirish")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")


# -----------------------------------------------------------------------------
# Phase S15b — program-choice screen
# -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ProducerDialogTemplates:
    """1c §4.4 — the buttonless brain-conducted 🧪 dialog frame."""

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    # toast_sent / toast_saved are GONE (owner 2026-07-04): the post-outcome
    # toast never displayed (the answer window dies during the model turn) —
    # the ✅ toast is now the brain's [[TOAST: …]] flashed instantly on press,
    # with FlowPrompts.brain_doing() as the code fallback.

    @staticmethod
    def unread_hint() -> str:
        # 1d §D-4.8: the dialog-entry hint when the lab answered (the unread
        # itself is read THROUGH the brain — LOCKED «через мозг»).
        return _t(
            ru="💬 есть ответ лаборатории — спроси меня",
            uz="💬 laboratoriya javobi bor — mendan so'rang",
        )

    @staticmethod
    def outcome_mismatch_banner() -> str:
        # №16b: the dispatch COMMITTED but its payload differs from what the
        # confirm screen showed — an honest "check the card" note, never the
        # failure banner (that would invite a duplicating re-✅).
        return _t(
            ru=(
                "⚠️ Отправка прошла, но карточка могла сохраниться не так, "
                "как в подтверждении — откройте карточку и проверьте"
            ),
            uz=(
                "⚠️ Yuborish o'tdi, lekin karta tasdiqlashdagidek "
                "saqlanmagan bo'lishi mumkin — kartani ochib tekshiring"
            ),
        )


@dataclass(frozen=True, slots=True)
class ReceiveTemplates:
    """1d §D-4.3 — receive-side card lines (lab milestones + identity)."""

    @staticmethod
    def question_to_doctor() -> str:
        """f9 §4.10: the owner-FIXED question line wording (no counter yet)."""
        return _t(ru="вопрос врачу", uz="shifokorga savol")

    @staticmethod
    def question_to_doctor_days(days: int) -> str:
        """fix-5 (owner 2026-07-26): an OPEN question grows the SAME day counter
        as the doctor wait line — «he asked once» becomes «and nobody answered
        for a week». Mirrors `waiting_conclusion_days` in shape."""
        return _t(
            ru=f"вопрос врачу {days} дн.",
            uz=f"shifokorga savol {days} kun",
        )

    @staticmethod
    def question_to_lab() -> str:
        """T12: the lab's own formal question, one rung below the doctor's."""
        return _t(ru="вопрос лаборатории", uz="laboratoriyaga savol")

    @staticmethod
    def question_to_lab_days(days: int) -> str:
        """The same growing counter the doctor question wears — «asked once»
        becomes «and the lab has been silent for a week»."""
        return _t(
            ru=f"вопрос лаборатории {days} дн.",
            uz=f"laboratoriyaga savol {days} kun",
        )

    @staticmethod
    def taking_analyses() -> str:
        # C-Exec-5: absolute-date prefix comes from the render (DL-S14-9 —
        # no relative-date words on card surfaces).
        return _t(ru="сдаёт анализы", uz="tahlil topshiryapti")

    @staticmethod
    def waiting_results(days: int) -> str:
        return _t(
            ru=f"ждём результат {days} дн.",
            uz=f"natijani kutyapmiz {days} kun",
        )

    @staticmethod
    def waiting_conclusion() -> str:
        """The conveyor blue 🥼 tail on dispatch day (no day counter yet)."""
        return _t(ru="ждём заключение", uz="xulosani kutyapmiz")

    @staticmethod
    def waiting_conclusion_days(days: int) -> str:
        """The conveyor blue 🥼 tail with the days-waiting counter."""
        return _t(
            ru=f"ждём заключение {days} дн.",
            uz=f"xulosani kutyapmiz {days} kun",
        )

    @staticmethod
    def lab_no_show_fact() -> str:
        # The lab knows no reason — the bare fact only (LOCKED «auto-close»).
        # F2-42: the SOURCE label is bold, its words regular. Rendered through
        # `md_to_telegram_html` at the accordion boundary (templates.md §13).
        return _t(
            ru="**Лаборатория:** девушка не пришла",
            uz="**Laboratoriya:** qiz kelmadi",
        )

    @staticmethod
    def no_deviations() -> str:
        return _t(
            ru="✅ Отклонений не обнаружено — все показатели в норме",
            uz="✅ Og'ishlar topilmadi — barcha ko'rsatkichlar normada",
        )

    @staticmethod
    def deviation_line(d: Deviation) -> str:
        if d.kind == "finding":
            # ф3 §4.4: a УЗИ finding — form-verbatim medical text, same both langs.
            # An empty conclusion (has_finding=True but no text) renders the label
            # alone, never a dangling `⚠️ {label}: `.
            line = (
                f"⚠️ {d.label}: {d.finding_text}" if d.finding_text else f"⚠️ {d.label}"
            )
            return _t(ru=line, uz=line)
        # Direction as an arrow, never colour (owner is colour-blind).
        arrow = "↑" if d.flag == "above" else "↓"
        return _t(
            ru=f"• {d.name}: {d.value} {d.unit} (норма {d.reference}) {arrow}",
            uz=f"• {d.name}: {d.value} {d.unit} (norma {d.reference}) {arrow}",
        )

    @staticmethod
    def pending_identity_line() -> str:
        return _t(
            ru="⚠️ жду ответа: та же ли девушка",
            uz="⚠️ javob kutyapman: o'sha qizmi",
        )

    @staticmethod
    def pending_identity_full(other_contact_id: int) -> str:
        return _t(
            ru=(
                f"Нашлось совпадение с карточкой №{other_contact_id} — жду "
                "подтверждения менеджера, та же ли это девушка"
            ),
            uz=(
                f"№{other_contact_id} karta bilan moslik topildi — "
                "menejerdan o'sha qiz ekanini tasdiqlashini kutyapman"
            ),
        )


@dataclass(frozen=True, slots=True)
class ProgramChoiceTemplates:
    """1c §4.4: the 2-button program screen is GONE (the brain sets the
    program via set_switch_program); only the donor age popup remains — the
    doctor-2nd gate still uses it. (popup_donor_rejected died with the button
    flow: the brain-tool path returns its own refusal text.)"""

    @staticmethod
    def popup_donor_age_limit() -> str:
        return _t(
            ru="⚠️ Девушка старше 31, не может быть донором",
            uz="⚠️ Qiz 31 yoshdan katta, donor bo'la olmaydi",
        )

    @staticmethod
    def popup_donor_rejected_2nd() -> str:
        # fix-3 §4.5E, owner wording 2026-07-08: the 2nd doctor declined her
        # as a donor — say that, not a global-sounding "donation is closed".
        return _t(
            ru="⚠️ Врач отказал — не может быть донором",
            uz="⚠️ Shifokor rad etdi — donor bo'la olmaydi",
        )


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
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")


@dataclass(frozen=True, slots=True)
class DonorVerdictRejectedTemplates:
    """[❌ Не подходит] → LLM text-input flow strings."""

    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")


# f9 §4.10: who voiced the ruling, shown in the answer tail.
_CLINICIAN_LABEL: dict[str, tuple[str, str]] = {
    "doctor": ("врач", "shifokor"),
    "chief_doctor": ("главврач", "bosh shifokor"),
    "nurse": ("медсестра", "hamshira"),
}


class VerdictLabel(StrEnum):
    """The six outcomes the doctor accordion names in full (owner 2026-07-27).

    A closed set, so a new outcome cannot be invented at a render site — and the
    exhaustiveness test reds until every member has a rendering."""

    APPROVED = "approved"
    APPROVED_TREATMENT = "approved_treatment"
    APPROVED_RETAKE = "approved_retake"
    PRELIMINARY = "preliminary_approved"
    CURE_FIRST = "cure_first"
    REJECTED = "rejected"


_VERDICT_LABEL_TEXT: dict[VerdictLabel, tuple[str, str]] = {
    VerdictLabel.APPROVED: ("Подходит", "To'g'ri keladi"),
    VerdictLabel.APPROVED_TREATMENT: (
        "Подходит и лечение",
        "To'g'ri keladi va davolash",
    ),
    VerdictLabel.APPROVED_RETAKE: (
        "Подходит и досдача",
        "To'g'ri keladi va qayta topshirish",
    ),
    VerdictLabel.PRELIMINARY: ("Предварительно подходит", "Dastlabki to'g'ri keladi"),
    VerdictLabel.CURE_FIRST: ("Сначала лечение", "Avval davolash"),
    VerdictLabel.REJECTED: ("Не подходит", "Mos emas"),
}


def verdict_label_line(label: VerdictLabel) -> str:
    """`**Подходит**` — bold, own line, bilingual (F2-59, owner 2026-07-27).

    The RENDER bolds it: fix phases 1-5 are code-only, so the brain-writes-bold
    branch is off the table. `md_to_telegram_html` converts it at the accordion
    boundary, like every other bold label (templates.md §13)."""
    ru, uz = _VERDICT_LABEL_TEXT[label]
    return _t(ru=f"**{ru}**", uz=f"**{uz}**")


def verdict_label_for(
    verdict: str | None, *, has_treatment: bool, has_retake: bool
) -> VerdictLabel | None:
    """Map a folded verdict + its plan to the label — ONE pure function, so the
    card and the list can never name the same outcome differently."""
    if verdict is None:
        return None
    if verdict == "rejected":
        return VerdictLabel.REJECTED
    if verdict == "cure_first":
        return VerdictLabel.CURE_FIRST
    if verdict == "preliminary_approved":
        return VerdictLabel.PRELIMINARY
    if verdict in {"approved", "ok"}:
        if has_treatment:
            return VerdictLabel.APPROVED_TREATMENT
        if has_retake:
            return VerdictLabel.APPROVED_RETAKE
        return VerdictLabel.APPROVED
    return None


def question_answer_full(
    *,
    question_ru: str,
    question_uz: str,
    answer_ru: str,
    answer_uz: str,
    clinician_kind: str | None,
) -> tuple[str, str]:
    """The ONE Q/A expandable composer (f9 §4.10 — rule of three at birth:
    card, list, idle).

    Open question → («Вопрос: …», «Savol: …»); answered → «Вопрос: … / Ответ: …
    (врач)» with the clinician label. Cross-language fallback is
    `format_full_text_block`'s job downstream.
    """
    ru = f"Вопрос: {question_ru}" if question_ru else ""
    uz = f"Savol: {question_uz}" if question_uz else ""
    if not answer_ru and not answer_uz:
        return ru, uz
    # fix-5 (owner 2026-07-27): NO role tag anywhere this composer renders —
    # «Вопрос: … / Ответ: …» and nothing else. Supersedes f9's «(врач)» tail;
    # `clinician_kind` stays on the signature because callers still pass it and
    # the fold still records WHO answered.
    tail_ru = tail_uz = ""
    if answer_ru:
        ru = (
            f"{ru} / Ответ: {answer_ru}{tail_ru}"
            if ru
            else (f"Ответ: {answer_ru}{tail_ru}")
        )
    if answer_uz:
        uz = (
            f"{uz} / Javob: {answer_uz}{tail_uz}"
            if uz
            else (f"Javob: {answer_uz}{tail_uz}")
        )
    return ru, uz
