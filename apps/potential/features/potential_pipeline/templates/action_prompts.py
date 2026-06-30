"""Per-action text/calendar prompts for every potential-pipeline flow (Bug 3).

Each flow shows its OWN bold instruction line instead of the generic
`«Введите текст…»` / `«Выбери дату»`. Every prompt is rendered AFTER a screen
header (card + track-state line), so each line is a terse `<b>«…»</b>`
instruction — mirroring `FlowPrompts.text_input()` / `_prolong_prompt`.

`*_text()` → the LLM/text step (imperative). `*_date()` → the calendar step
(a clear question/label). Wired via `static_prompt(...)` into
`TextInputLLMConfig.prompt_text` / `DatePickerConfig.title_text`, passed to
`show_stage2_calendar(title_text=...)`, or rendered inline in `enter_*`/picker
handlers.

RU is verbatim from the Phase A design tables; UZ is a faithful draft confirmed
at the spec-finalize step. NO Russian outside `_t(...)` — bilingual per
`.claude/rules/templates.md`.
"""

from __future__ import annotations

from dataclasses import dataclass

from libs.core.i18n import _t


def _b(text: str) -> str:
    return f"<b>«{text}»</b>"


@dataclass(frozen=True, slots=True)
class ActionPrompts:
    """Terse bold per-action prompts (text step) + calendar titles (date step)."""

    # ---- Track C — «Другое» -------------------------------------------------

    @staticmethod
    def other_describe_text() -> str:
        return _t(ru=_b("Опишите, чего ждём"), uz=_b("Nimani kutayotganimizni yozing"))

    @staticmethod
    def other_until_date() -> str:
        return _t(ru=_b("До какой даты ждём?"), uz=_b("Qaysi sanagacha kutamiz?"))

    @staticmethod
    def other_complete_date() -> str:
        return _t(ru=_b("Дата завершения"), uz=_b("Tugatish sanasi"))

    @staticmethod
    def other_cancel_text() -> str:
        return _t(
            ru=_b("Укажите причину отмены"),
            uz=_b("Bekor qilish sababini yozing"),
        )

    @staticmethod
    def other_cancel_date() -> str:
        return _t(ru=_b("Дата отмены"), uz=_b("Bekor qilish sanasi"))

    @staticmethod
    def other_reschedule_text() -> str:
        return _t(
            ru=_b("Укажите причину переноса"),
            uz=_b("Ko'chirish sababini yozing"),
        )

    @staticmethod
    def other_reschedule_date() -> str:
        return _t(
            ru=_b("До какой даты перенести?"),
            uz=_b("Qaysi sanagacha ko'chiramiz?"),
        )

    # ---- Track A — Кок / месячные ------------------------------------------

    @staticmethod
    def coke_start_date() -> str:
        return _t(ru=_b("В какой день начала?"), uz=_b("Qaysi kuni boshladi?"))

    @staticmethod
    def coke_finish_date() -> str:
        return _t(ru=_b("Когда закончила Кок?"), uz=_b("Kokni qachon tugatdi?"))

    @staticmethod
    def coke_extend_text() -> str:
        # coke_extend is text-only — it persists `business_today()`, no calendar
        # step (so no `coke_extend_date`). See track_a/coke_extend_flow.py.
        return _t(
            ru=_b("Укажите причину продления Кок"),
            uz=_b("Kokni uzaytirish sababini yozing"),
        )

    @staticmethod
    def coke_stop_text() -> str:
        return _t(
            ru=_b("Укажите причину, почему перестала пить Кок"),
            uz=_b("Kokni ichishni nega to'xtatganini yozing"),
        )

    @staticmethod
    def coke_stop_date() -> str:
        return _t(ru=_b("Когда перестала пить Кок?"), uz=_b("Kokni qachon to'xtatdi?"))

    @staticmethod
    def period_waiting_date() -> str:
        return _t(
            ru=_b("Когда должны прийти месячные?"),
            uz=_b("Oylik qachon kelishi kerak?"),
        )

    @staticmethod
    def period_started_date() -> str:
        return _t(ru=_b("Когда начались месячные?"), uz=_b("Oylik qachon boshlandi?"))

    @staticmethod
    def period_cancel_text() -> str:
        return _t(ru=_b("Укажите причину отказа"), uz=_b("Rad etish sababini yozing"))

    @staticmethod
    def period_cancel_date() -> str:
        return _t(ru=_b("Дата отказа"), uz=_b("Rad etish sanasi"))

    @staticmethod
    def period_reschedule_text() -> str:
        return _t(
            ru=_b("Укажите причину переноса"),
            uz=_b("Ko'chirish sababini yozing"),
        )

    @staticmethod
    def period_reschedule_date() -> str:
        return _t(ru=_b("На какую дату перенести?"), uz=_b("Qaysi sanaga ko'chiramiz?"))

    # ---- Track B1 — Анализы -------------------------------------------------

    @staticmethod
    def analyses_appointment_date() -> str:
        return _t(
            ru=_b("В какой день придёт на анализы?"),
            uz=_b("Qaysi kuni tahlilga keladi?"),
        )

    @staticmethod
    def analyses_submit_date() -> str:
        return _t(ru=_b("Когда сдала анализы?"), uz=_b("Tahlillarni qachon topshirdi?"))

    @staticmethod
    def analyses_cancel_text() -> str:
        return _t(
            ru=_b("Укажите причину, почему не пришла"),
            uz=_b("Nega kelmaganini yozing"),
        )

    @staticmethod
    def analyses_cancel_date() -> str:
        return _t(ru=_b("Не пришла в какой день?"), uz=_b("Qaysi kuni kelmadi?"))

    @staticmethod
    def analyses_reschedule_text() -> str:
        return _t(
            ru=_b("Укажите причину переноса анализов"),
            uz=_b("Tahlillarni ko'chirish sababini yozing"),
        )

    @staticmethod
    def analyses_reschedule_date() -> str:
        return _t(ru=_b("На какую дату перенести?"), uz=_b("Qaysi sanaga ko'chiramiz?"))

    # ---- Track B2 — 1-й врач ------------------------------------------------

    @staticmethod
    def doctor_1st_date() -> str:
        return _t(
            ru=_b("Когда ждёшь ответ врача?"),
            uz=_b("Shifokor javobini qachon kutamiz?"),
        )

    @staticmethod
    def verdict_ok_date() -> str:
        return _t(ru=_b("Когда врач одобрил?"), uz=_b("Shifokor qachon tasdiqladi?"))

    @staticmethod
    def treatment_describe_text() -> str:
        return _t(ru=_b("Опишите лечение"), uz=_b("Davolashni yozing"))

    @staticmethod
    def treatment_supplement_text() -> str:
        return _t(
            ru=_b("🔁 Что добавил врач к текущему лечению?"),
            uz=_b("🔁 Shifokor joriy davolashga nima qo'shdi?"),
        )

    @staticmethod
    def treatment_end_date() -> str:
        return _t(ru=_b("До какой даты лечение?"), uz=_b("Qaysi sanagacha davolanadi?"))

    @staticmethod
    def verdict_rejected_text() -> str:
        return _t(ru=_b("Укажите причину отказа"), uz=_b("Rad etish sababini yozing"))

    @staticmethod
    def verdict_rejected_date() -> str:
        return _t(ru=_b("Дата отказа"), uz=_b("Rad etish sanasi"))

    @staticmethod
    def doctor_1st_reschedule_text() -> str:
        return _t(
            ru=_b("Укажите причину переноса врача"),
            uz=_b("Shifokorni ko'chirish sababini yozing"),
        )

    @staticmethod
    def doctor_1st_reschedule_date() -> str:
        return _t(ru=_b("На какую дату перенести?"), uz=_b("Qaysi sanaga ko'chiramiz?"))

    # ---- Track B2 — 2-й врач ------------------------------------------------

    @staticmethod
    def doctor_2nd_date() -> str:
        return _t(
            ru=_b("Когда ждёшь ответ 2-го врача?"),
            uz=_b("2-shifokor javobini qachon kutamiz?"),
        )

    @staticmethod
    def donor_verdict_ok_date() -> str:
        return _t(ru=_b("Когда врач одобрил?"), uz=_b("Shifokor qachon tasdiqladi?"))

    @staticmethod
    def donor_verdict_rejected_text() -> str:
        return _t(ru=_b("Укажите причину отказа"), uz=_b("Rad etish sababini yozing"))

    @staticmethod
    def donor_verdict_rejected_date() -> str:
        return _t(ru=_b("Дата отказа"), uz=_b("Rad etish sanasi"))

    @staticmethod
    def doctor_2nd_reschedule_text() -> str:
        return _t(
            ru=_b("Укажите причину переноса 2-го врача"),
            uz=_b("2-shifokorni ko'chirish sababini yozing"),
        )

    @staticmethod
    def doctor_2nd_reschedule_date() -> str:
        return _t(ru=_b("На какую дату перенести?"), uz=_b("Qaysi sanaga ko'chiramiz?"))

    # ---- Track B4 — Лечение -------------------------------------------------

    @staticmethod
    def treatment_done_date() -> str:
        return _t(
            ru=_b("Когда закончила лечение?"),
            uz=_b("Davolanishni qachon tugatdi?"),
        )

    @staticmethod
    def treatment_prolong_text() -> str:
        return _t(
            ru=_b("Опишите, что изменилось в лечении"),
            uz=_b("Davolanishda nima o'zgarganini yozing"),
        )

    @staticmethod
    def treatment_prolong_date() -> str:
        return _t(ru=_b("До какой даты лечение?"), uz=_b("Qaysi sanagacha davolanadi?"))

    @staticmethod
    def treatment_cancel_text() -> str:
        return _t(ru=_b("Почему не лечилась?"), uz=_b("Nega davolanmadi?"))

    @staticmethod
    def treatment_cancel_date() -> str:
        return _t(
            ru=_b("Когда бросила лечение?"),
            uz=_b("Davolanishni qachon tashladi?"),
        )

    # ---- Track D — ДИФ ------------------------------------------------------

    @staticmethod
    def dif_entry_date() -> str:
        return _t(ru=_b("Когда укол ДИФ?"), uz=_b("DIF ukoli qachon?"))

    @staticmethod
    def dif_ok_date() -> str:
        return _t(ru=_b("Когда уколола?"), uz=_b("Qachon qildi?"))

    @staticmethod
    def dif_reschedule_text() -> str:
        return _t(
            ru=_b("Укажите причину переноса ДИФ"),
            uz=_b("DIF ko'chirish sababini yozing"),
        )

    @staticmethod
    def dif_reschedule_date() -> str:
        return _t(ru=_b("На какую дату перенести?"), uz=_b("Qaysi sanaga ko'chiramiz?"))

    @staticmethod
    def dif_skip_text() -> str:
        return _t(
            ru=_b("Укажите причину, почему не укололи ДИФ"),
            uz=_b("DIF nega qilinmaganini yozing"),
        )

    @staticmethod
    def dif_skip_date() -> str:
        return _t(ru=_b("Когда не уколола?"), uz=_b("Qaysi kuni qilmadi?"))

    # ---- Track D — Перелёт --------------------------------------------------

    @staticmethod
    def flight_entry_date() -> str:
        return _t(ru=_b("Когда вылет?"), uz=_b("Parvoz qachon?"))

    @staticmethod
    def fly_ok_date() -> str:
        return _t(ru=_b("Когда улетела?"), uz=_b("Qachon uchib ketdi?"))

    @staticmethod
    def flight_reschedule_text() -> str:
        return _t(
            ru=_b("Укажите причину переноса вылета"),
            uz=_b("Parvozni ko'chirish sababini yozing"),
        )

    @staticmethod
    def flight_reschedule_date() -> str:
        return _t(ru=_b("На какую дату перенести?"), uz=_b("Qaysi sanaga ko'chiramiz?"))

    @staticmethod
    def not_flown_text() -> str:
        return _t(
            ru=_b("Укажите причину, почему не улетела"),
            uz=_b("Nega uchib ketmaganini yozing"),
        )

    @staticmethod
    def not_flown_date() -> str:
        return _t(ru=_b("Когда не улетела?"), uz=_b("Qaysi kuni uchmadi?"))

    # ---- Прочие (вне треков) ------------------------------------------------

    @staticmethod
    def return_custom_text() -> str:
        return _t(
            ru=_b("Укажите причину возврата в обзвон"),
            uz=_b("Qo'ng'iroqlarga qaytarish sababini yozing"),
        )

    @staticmethod
    def archive_custom_text() -> str:
        return _t(ru=_b("Укажите причину архива"), uz=_b("Arxivlash sababini yozing"))


__all__ = ["ActionPrompts"]
