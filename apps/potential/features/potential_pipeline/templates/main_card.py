"""Bilingual templates for main card -- §3.9 button labels + mode banners + popups."""

from __future__ import annotations

from dataclasses import dataclass

from libs.core.i18n import _t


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
            uz=f"⚠️ Anketa bo'yicha u {age} yoshda — yoshini pasport bilan "
            "tasdiqlang",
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
    def popup_age_stop(age: int) -> str:
        # fix-3 §4.5C (owner text, 🔴 first). Stays a toast (middleware.md §5).
        return _t(
            ru=(
                f"🔴 По паспорту ей {age} — программы доступны до 40. "
                "Проверьте данные кнопкой ✏️ или отправьте в архив."
            ),
            uz=(
                f"🔴 Pasport bo'yicha u {age} yoshda — dasturlar 40 "
                "yoshgacha. Ma'lumotlarni ✏️ orqali tekshiring yoki "
                "arxivga yuboring."
            ),
        )

    @staticmethod
    def popup_dif_blocked_donor() -> str:
        return _t(
            ru="⚠️ Донорам ДИФ не колют — программа «донор»",
            uz="⚠️ Donorlarga DIF qilinmaydi — dastur «donor»",
        )

    @staticmethod
    def popup_dif_blocked_surrogate_donor() -> str:
        return _t(
            ru="⚠️ ДИФ при «сурмама и донор» колют позже в Киеве — здесь не назначаем",
            uz="⚠️ «Surma'ma + donor» dasturida DIF keyinroq Kiyevda qilinadi — "
            "bu yerda belgilamaymiz",
        )

    @staticmethod
    def popup_doctor_rejected() -> str:
        return _t(
            ru="⚠️ Врач отказал — действия заблокированы",
            uz="⚠️ Shifokor rad etdi — harakatlar bloklangan",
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
    def popup_returned_to_queue() -> str:
        return _t(
            ru="↩️ Возвращена в обзвон",
            uz="↩️ Qo'ng'iroqqa qaytarildi",
        )
