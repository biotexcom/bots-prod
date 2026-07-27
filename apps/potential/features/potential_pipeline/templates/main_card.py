"""Bilingual templates for main card -- §3.9 button labels + mode banners + popups."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from apps.potential.common.constants import POPUP_MAX_LEN
from libs.core.i18n import _t

if TYPE_CHECKING:
    from apps.potential.services.program_age_block import GateCause


@dataclass(frozen=True, slots=True)
class MainCardTemplates:
    # --- Track empty placeholders (Режим 1) ---
    @staticmethod
    def track_a_empty() -> str:
        return _t(
            ru="⏳ Цикл/Коки — не назначено",
            uz="⏳ Sikl/Koki — tayinlanmagan",
        )

    @staticmethod
    def track_b_empty() -> str:
        return _t(
            ru="🧪 Анализы — не назначено",
            uz="🧪 Tahlillar — tayinlanmagan",
        )

    # --- Mode banners (Режимы 3/4/5 stub) ---
    @staticmethod
    def line_anketa_age_unconfirmed(age: int) -> str:
        # fix-3 §4.5B: anketa-only >40 — the card stays alive, 🧪 open.
        return _t(
            ru=f"⚠️ По анкете ей {age} — подтвердите возраст паспортом",
            uz=f"⚠️ Anketa bo'yicha u {age} yoshda — yoshini pasport bilan tasdiqlang",
        )

    # --- Button labels ---
    @staticmethod
    def btn_period() -> str:
        return _t(ru="🌙 Месячные", uz="🌙 Oylik")

    @staticmethod
    def btn_analyses() -> str:
        return _t(ru="🧪 Анализы", uz="🧪 Tahlillar")

    @staticmethod
    def btn_doctor_1st() -> str:
        return _t(ru="🥼 1-й врач", uz="🥼 1-shifokor")

    @staticmethod
    def btn_treatment() -> str:
        return _t(ru="🤒 Лечение", uz="🤒 Davolash")

    @staticmethod
    def btn_other() -> str:
        return _t(ru="🔖 Другое", uz="🔖 Boshqa")

    @staticmethod
    def btn_final() -> str:
        return _t(ru="✈️ Вылет", uz="✈️ Parvoz")

    @staticmethod
    def btn_dif() -> str:
        return _t(ru="💉 ДИФ", uz="💉 DIF")

    @staticmethod
    def btn_edit() -> str:
        return _t(ru="✏️ Изменить", uz="✏️ O'zgartirish")

    @staticmethod
    def btn_return_to_queue() -> str:
        return _t(ru="↩️ В обзвон", uz="↩️ Qo'ng'iroqlar ro'yxatiga")

    @staticmethod
    def btn_archive() -> str:
        return _t(ru="🗑 В архив", uz="🗑 Arxivga")

    @staticmethod
    def btn_back_to_list() -> str:
        return _t(ru="◀ К списку", uz="◀ Ro'yxatga qaytish")

    @staticmethod
    def btn_transfer() -> str:
        return _t(ru="🔄 Передать", uz="🔄 Topshirish")

    @staticmethod
    def btn_coke() -> str:
        return _t(ru="💊 Коки", uz="💊 Koklar")

    @staticmethod
    def btn_donor_2nd() -> str:
        return _t(ru="🥼🥼 2-й врач", uz="🥼🥼 2-shifokor")

    # --- Popups ---
    @staticmethod
    def popup_contact_not_found() -> str:
        return _t(
            ru="⚠️ Карточка не найдена — список обновлён",
            uz="⚠️ Karta topilmadi — ro'yxat yangilangan",
        )

    @staticmethod
    def popup_validation_required(missing: list[str] | None = None) -> str:
        if not missing:
            return _t(
                ru="⚠️ Заполни анкету полностью",
                uz="⚠️ Anketani to'liq to'ldir",
            )
        _field_labels: dict[str, str] = {
            "phone": _t(ru="телефон", uz="telefon"),
            "name": _t(ru="имя", uz="ism"),
            "age": _t(ru="возраст", uz="yosh"),
            "city": _t(ru="область", uz="viloyat"),
            "height": _t(ru="рост", uz="bo'y"),
            "weight": _t(ru="вес", uz="vazn"),
            "cesarean_count": _t(ru="кесарево", uz="kesarevo"),
            "children_count": _t(ru="дети", uz="bolalar"),
        }
        names = ", ".join(_field_labels.get(f, f) for f in missing)
        return _t(
            ru=f"⚠️ Заполните: {names}",
            uz=f"⚠️ To'ldiring: {names}",
        )

    @staticmethod
    def popup_save_failed_retry() -> str:
        """Shown when an infra error (`FinaleWriteError`) blocks the write."""
        return _t(
            ru="⚠️ Сохранение не удалось, повтори",
            uz="⚠️ Saqlash bo'lmadi, qayta urin",
        )

    @staticmethod
    def popup_active_tracks_block_action() -> str:
        return _t(
            ru="⚠️ Завершите активные действия",
            uz="⚠️ Faol harakatlarni yakunlang",
        )

    @staticmethod
    def popup_close_other_first() -> str:
        return _t(
            ru="⚠️ Сначала закрой «Другое»",
            uz="⚠️ Avval «Boshqa»ni yop",
        )

    @staticmethod
    def popup_close_actions_for_other() -> str:
        return _t(
            ru="⚠️ Сначала закрой активные действия",
            uz="⚠️ Avval faol harakatlarni yop",
        )

    @staticmethod
    def popup_door_doctor_refused(reason: str) -> str:
        """F2-65: a door closed by a doctor's ruling — his own words, clipped to
        the 200-char callback-answer transport limit."""
        return _t(
            ru=f"⚠️ Врач отказал: {reason}",
            uz=f"⚠️ Shifokor rad etdi: {reason}",
        )[:POPUP_MAX_LEN]

    @staticmethod
    def popup_door_age_surrogate() -> str:
        """F2-65: the surrogate door closed by age (mirrors the shipped donor pair).

        Owner-authored 2026-07-26, wired by his ruling 2026-07-27 — it REPLACES
        the older `popup_age_stop(age)` on every age door."""
        return _t(
            ru="⚠️ Девушка старше 40, не может быть сурмамой",
            uz="⚠️ Qiz 40 yoshdan katta, surmama bo'la olmaydi",
        )

    @staticmethod
    def popup_door_full_stop() -> str:
        """F2-65: the girl is finished — every dispatch-shaped action is closed.

        Owner-authored 2026-07-26, wired by his ruling 2026-07-27: it is the
        full-stop door's text when no doctor's words were recorded."""
        return _t(
            ru="⚠️ Работа с девушкой завершена — действие недоступно",
            uz="⚠️ Qiz bilan ish yakunlangan — amal mavjud emas",
        )

    @staticmethod
    def popup_dif_blocked_donor() -> str:
        # fix-4 §4.10 (owner text — «не колется», not «не колют»).
        return _t(
            ru="⚠️ Донорам ДИФ не колется",
            uz="⚠️ Donorlarga DIF qilinmaydi",
        )

    @staticmethod
    def popup_dif_blocked_surrogate_donor() -> str:
        # ф6 §4.16-D (owner verbatim RU).
        return _t(
            ru="⚠️ При «сурмама и донор» ДИФ не назначаем — его сделают позже в клинике",
            uz="⚠️ «Surma'ma va donor» dasturida DIF belgilanmaydi — "
            "uni keyinroq klinikada qiladi",
        )

    @staticmethod
    def popup_doctor_rejected() -> str:
        # ф6 §4.16-D (owner verbatim RU) — the §4.1-6 global stop.
        return _t(
            ru="🔴 Врач отказал — девушку можно только в архив",
            uz="🔴 Shifokor rad etdi — qizni faqat arxivga",
        )

    @staticmethod
    def popup_dif_cure_first() -> str:
        """§4.16-D: ДИФ closed until the doctor clears his cure-first plan."""
        return _t(
            ru="⚠️ Врач назначил лечение — ДИФ откроется после его «подходит»",
            uz="⚠️ Shifokor davolash tayinladi — DIF uning «to'g'ri keladi»sidan "
            "keyin ochiladi",
        )

    @staticmethod
    def popup_flight_cure_first() -> str:
        """§4.16-D: Вылет closed until the doctor clears his cure-first plan."""
        return _t(
            ru="⚠️ Врач назначил лечение — вылет откроется после его «подходит»",
            uz="⚠️ Shifokor davolash tayinladi — uchish uning «to'g'ri keladi»sidan "
            "keyin ochiladi",
        )

    @staticmethod
    def popup_flight_doctor2_pending() -> str:
        """§4.16-D: pure-donor Вылет closed until doctor 2 approves."""
        return _t(
            ru="⚠️ Вылет откроется после заключения 2-го врача",
            uz="⚠️ Uchish 2-shifokor xulosasidan keyin ochiladi",
        )

    @staticmethod
    def popup_flight_doctor2_rejected() -> str:
        """f7 T14 bug #3 (owner Q5): pure-donor Вылет closed by d2's reject."""
        return _t(
            ru="🔴 2-й врач отказал — вылет закрыт",
            uz="🔴 2-shifokor rad etdi — uchish yopiq",
        )

    @staticmethod
    def popup_flight_both_doctors() -> str:
        """§4.16-D: сурмама+донор Вылет closed until both doctors approve."""
        return _t(
            ru="⚠️ Вылет откроется, когда решат оба врача",
            uz="⚠️ Uchish ikkala shifokor hal qilganda ochiladi",
        )

    @staticmethod
    def popup_dif_verdict_pending() -> str:
        """§4.16-D: ДИФ closed while the doctor verdict is still pending."""
        return _t(
            ru="⚠️ Ждём заключение врача — ДИФ пока закрыт",
            uz="⚠️ Shifokor xulosasini kutyapmiz — DIF hozircha yopiq",
        )

    @staticmethod
    def popup_flight_verdict_pending() -> str:
        """§4.16-D: Вылет closed while the doctor verdict is still pending."""
        return _t(
            ru="⚠️ Ждём заключение врача — вылет пока закрыт",
            uz="⚠️ Shifokor xulosasini kutyapmiz — uchish hozircha yopiq",
        )

    @staticmethod
    def popup_session_expired() -> str:
        """FSM data evicted (Redis TTL / restart) while the trainee was mid-flow.

        Shown when stage 2 (calendar pick) detects required FSM keys missing;
        also reused as the stale flow-button notice (dead [edit/cancel/confirm]
        clicks — text_input_cli stale paths + the stale_flow_button catch-all).
        """
        return _t(
            ru="⚠️ Сессия истекла, начни заново",
            uz="⚠️ Sessiya tugadi, qaytadan boshla",
        )

    @staticmethod
    def popup_flown() -> str:
        return _t(
            ru="✈️ Улетела на программу",
            uz="✈️ Dasturga uchib ketdi",
        )

    @staticmethod
    def popup_archived() -> str:
        return _t(
            ru="🗑 Перемещена в архив",
            uz="🗑 Arxivga ko'chirildi",
        )

    @staticmethod
    def popup_dif_surrogate_pre_entry() -> str:
        """f9 §4.7 (owner-APPROVED 2026-07-20): сурмама closed before analyses."""
        return _t(
            ru="🔴 Врач отказал в программе сурмама — ДИФ закрыт",
            uz="🔴 Shifokor surmama dasturini rad etdi — DIF yopiq",
        )

    @staticmethod
    def popup_pre_entry_stop() -> str:
        """f9 §4.7 (owner-APPROVED 2026-07-20): both programs closed pre-entry."""
        return _t(
            ru="🔴 Врач отказал до анализов — девушку можно только в архив",
            uz="🔴 Shifokor tahlillargacha rad etdi — qizni faqat arxivga",
        )

    @staticmethod
    def popup_returned_to_queue() -> str:
        return _t(
            ru="↩️ Возвращена в обзвон",
            uz="↩️ Qo'ng'iroqqa qaytarildi",
        )


# ф6 §4.5: the ONE cause → toast selector (many consumers, one mapping).
_DIF_CAUSE_POPUPS = {
    "donor_program": MainCardTemplates.popup_dif_blocked_donor,
    "surrogate_donor_program": MainCardTemplates.popup_dif_blocked_surrogate_donor,
    "cure_first": MainCardTemplates.popup_dif_cure_first,
    "verdict_pending": MainCardTemplates.popup_dif_verdict_pending,
    "surrogate_pre_entry": MainCardTemplates.popup_dif_surrogate_pre_entry,
}
_FLIGHT_CAUSE_POPUPS = {
    "cure_first": MainCardTemplates.popup_flight_cure_first,
    "verdict_pending": MainCardTemplates.popup_flight_verdict_pending,
    "doctor2_pending": MainCardTemplates.popup_flight_doctor2_pending,
    "doctor2_rejected": MainCardTemplates.popup_flight_doctor2_rejected,
    "both_doctors": MainCardTemplates.popup_flight_both_doctors,
}


def popup_for_cause(cause: GateCause, *, gate: Literal["dif", "flight"]) -> str:
    """Map a ConduitGates cause to its owner-approved toast (§4.16-D). The global
    reject stop shares one text across both gates."""
    if cause == "rejected_stop":
        return MainCardTemplates.popup_doctor_rejected()
    if cause == "pre_entry_stop":
        # f9 §4.7: the pre-entry stop wears its own «до анализов» wording on
        # BOTH gates — the shipped reject-stop keeps its own.
        return MainCardTemplates.popup_pre_entry_stop()
    table = _DIF_CAUSE_POPUPS if gate == "dif" else _FLIGHT_CAUSE_POPUPS
    return table[cause]()
