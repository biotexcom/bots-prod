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
# Verdict-treatment flow (compound: text description -> end_date picker)


# -----------------------------------------------------------------------------
# Verdict-rejected flow (single text input -> 2-event txn)


# -----------------------------------------------------------------------------
# Treatment-prolong flow (compound: addition text -> new end_date)


# -----------------------------------------------------------------------------
# Treatment-cancel flow (not_treated)


# -----------------------------------------------------------------------------
# Mode 3 banner + restricted-keyboard buttons (rendered inside MainCard)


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


# f9 §4.10: who voiced the ruling, shown in the answer tail.
_CLINICIAN_LABEL: dict[str, tuple[str, str]] = {
    "doctor": ("врач", "shifokor"),
    "chief_doctor": ("главврач", "bosh shifokor"),
    "nurse": ("медсестра", "hamshira"),
}


class VerdictLabel(StrEnum):
    """The nine outcomes the doctor accordion names in full (owner 2026-07-27,
    extended by change 16 on 2026-07-29).

    A closed set, so a new outcome cannot be invented at a render site — and the
    exhaustiveness test reds until every member has a rendering.

    The label is ALWAYS the standard constant (owner: «шапки стандартные всегда»):
    a `when`-dated admission ruling never grows its date into the header — the date
    lives in the doctor's own words below it."""

    APPROVED = "approved"
    APPROVED_TREATMENT = "approved_treatment"
    APPROVED_RETAKE = "approved_retake"
    APPROVED_TREATMENT_RETAKE = "approved_treatment_retake"
    PRELIMINARY = "preliminary_approved"
    CURE_FIRST = "cure_first"
    REJECTED = "rejected"
    # Change 16: the admission ruling — an answer to «may she enter the program».
    PROGRAM_ALLOWED = "program_allowed"
    PROGRAM_DENIED = "program_denied"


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
    VerdictLabel.APPROVED_TREATMENT_RETAKE: (
        "Подходит, лечение и досдача",
        "To'g'ri keladi, davolash va qayta topshirish",
    ),
    VerdictLabel.PRELIMINARY: ("Предварительно подходит", "Dastlabki to'g'ri keladi"),
    VerdictLabel.CURE_FIRST: ("Сначала лечение", "Avval davolash"),
    VerdictLabel.REJECTED: ("Не подходит", "Mos emas"),
    VerdictLabel.PROGRAM_ALLOWED: (
        "Подходит в программу",
        "Dasturga to'g'ri keladi",
    ),
    VerdictLabel.PROGRAM_DENIED: (
        "Не подходит в программу",
        "Dasturga to'g'ri kelmaydi",
    ),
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
    if verdict == "treatment_needed":
        # Legacy manual verdict (`record_verdict_treatment`): approval WITH a
        # prescribed treatment, written as ANALYSIS_RESULT + a scheduled
        # treatment in ONE batch — so the treatment is attached by construction
        # and never rides the plan flags below. Post-work fix: this live value
        # fell through to None and lost its bold opener entirely.
        return VerdictLabel.APPROVED_TREATMENT
    if verdict in {"approved", "ok"}:
        # Change 16 item 7: BOTH first. `has_treatment` used to return here and
        # swallow the collect-list, so a manager who closed the treatment believed
        # the work was done while a re-take still stood in the plan.
        if has_treatment and has_retake:
            return VerdictLabel.APPROVED_TREATMENT_RETAKE
        if has_treatment:
            return VerdictLabel.APPROVED_TREATMENT
        if has_retake:
            return VerdictLabel.APPROVED_RETAKE
        return VerdictLabel.APPROVED
    return None
