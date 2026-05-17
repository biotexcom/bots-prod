"""Bilingual templates for main card -- §3.9 button labels + mode banners + popups."""

from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _t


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
    # --- Button labels ---
    @staticmethod
    def btn_period() -> str:
        return _t(ru="🌙 Месячные", uz="🌙 Oylik")

    @staticmethod
    def btn_analyses() -> str:
        return _t(ru="🧪 Анализы", uz="🧪 Tahlillar")

    @staticmethod
    def btn_doctor_1st() -> str:
        return _t(ru="🥼 1-й врач", uz="🥼 1-shifor")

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
    def btn_coke() -> str:
        return _t(ru="💊 Коки", uz="💊 Koklar")

    @staticmethod
    def btn_donor_2nd() -> str:
        return _t(ru="🥼🥼 2-й врач", uz="🥼🥼 2-shifor")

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
    def popup_analyses_no_coke() -> str:
        return _t(
            ru="⚠️ Сначала начните пить коки",
            uz="⚠️ Avval koklar ichishni boshlang",
        )

    @staticmethod
    def popup_analyses_coke_too_early() -> str:
        return _t(
            ru="⚠️ Коки пить минимум 6 дней",
            uz="⚠️ Koklar kamida 6 kun",
        )

    # --- Phase S5 mode-guard popups (cached-keyboard race protection) ---

    @staticmethod
    def popup_joined_program_recorded() -> str:
        """S14 Task 5.3 — toast shown after `[✅ Попала в программу]` succeeds.

        Replaces the Mode 4 IN_PROGRAM banner re-render. Contact disappears
        from the active list (status='in_program' filtered out), so the
        manager sees the list page after this popup fires.
        """
        return _t(
            ru="✅ Записано в программу",
            uz="✅ Dasturga yozildi",
        )

    @staticmethod
    def popup_track_blocked_rejected() -> str:
        """S14 Rule 1 — track-action button on a doctor-rejected card.

        Replaces the pre-S14 `popup_rejected_no_tracks` toast (which fired
        when the now-deleted Mode 3 4-button keyboard surfaced in cache).
        """
        return _t(
            ru="⚠️ Контакт получил отказ врача — продолжать действия нельзя",
            uz="⚠️ Doktor rad etdi — harakatlarni davom ettirib bo'lmaydi",
        )

    @staticmethod
    def popup_in_program() -> str:
        return _t(
            ru="⚠️ Девушка уже в программе — треки недоступны",
            uz="⚠️ Qiz dasturda — treklar mavjud emas",
        )

    @staticmethod
    def popup_not_joined() -> str:
        return _t(
            ru="⚠️ Девушка не попала в программу — треки недоступны",
            uz="⚠️ Qiz dasturga tushmagan — treklar mavjud emas",
        )

    @staticmethod
    def popup_other_active_blocks_ab() -> str:
        return _t(
            ru='⚠️ Сначала закрой "Другое"',
            uz='⚠️ Avval "Boshqa" ni yoping',
        )

    @staticmethod
    def popup_ab_active_blocks_other() -> str:
        return _t(
            ru="⚠️ Сначала отмени активные действия",
            uz="⚠️ Avval faol harakatlarni bekor qiling",
        )

    # --- Phase S6 Phase 2 exclusivity popups (Track C vs A/B) ---

    @staticmethod
    def popup_other_blocked_by_active_tracks() -> str:
        return _t(
            ru="⚠️ Сначала отмени активные действия",
            uz="⚠️ Avval faol harakatlarni bekor qil",
        )

    @staticmethod
    def popup_track_blocked_by_other() -> str:
        return _t(
            ru="⚠️ Сначала закрой 'Другое'",
            uz="⚠️ Avval 'Boshqa'-ni yoping",
        )

    # --- Phase S6 Phase 6 finale popups (Ветка A — joined-program branch) ---

    @staticmethod
    def popup_finale_preconditions_not_met() -> str:
        """Shown when [🏁 Финал] tapped before coke + analyses(ok) preconditions.

        Both branches strictly bilingual; ≤200 chars per Telegram callback toast
        limit (Bot API §answerCallbackQuery).
        """
        return _t(
            ru="⚠️ Доступно после курса коки + успешных анализов",
            uz="⚠️ Koks kursi + muvaffaqiyatli tahlillardan keyin",
        )

    @staticmethod
    def popup_coke_day_not_reached() -> str:
        return _t(
            ru="⚠️ Жди до 17-го дня коков",
            uz="⚠️ Koklarning 17-kunigacha kuting",
        )

    @staticmethod
    def popup_finale_already_done() -> str:
        """Shown when the finale-write race trips DB unique index.

        Indicates a stale-keyboard double-tap or cross-device race. Telegram
        callback-answer limit is 200 chars; both branches well under.
        """
        return _t(
            ru="⚠️ Уже зафиксировано — обнови карточку",
            uz="⚠️ Allaqachon yozildi — kartani yangila",
        )

    @staticmethod
    def popup_save_failed_retry() -> str:
        """Shown when an infra error (`FinaleWriteError`) blocks the write."""
        return _t(
            ru="⚠️ Сохранение не удалось, повтори",
            uz="⚠️ Saqlash bo'lmadi, qayta urin",
        )

    # --- Phase S6 Phase 6 finale sub-card text + button labels ---

    @staticmethod
    def sub_finale_prompt() -> str:
        return _t(
            ru="🏁 Финал — Чем закончилось?",
            uz="🏁 Yakun — Nima bilan tugadi?",
        )

    @staticmethod
    def btn_finale_joined() -> str:
        return _t(
            ru="🟢 Попала в программу",
            uz="🟢 Dasturga tushdi",
        )

    @staticmethod
    def btn_finale_not_joined() -> str:
        return _t(
            ru="🏁 Не попала в программу",
            uz="🏁 Dasturga tushmagan",
        )

    @staticmethod
    def btn_finale_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    # --- Phase S6 Phase 3 stale-guard popups (Track C compound flow) ---

    @staticmethod
    def popup_state_changed_refresh() -> str:
        """Card.mode flipped to a final mode while the trainee was mid-flow.

        Shown when stage 2 (calendar pick) detects `card.mode != NORMAL`.
        Bot API answerCallbackQuery limit: 200 chars.
        """
        return _t(
            ru="⚠️ Статус изменился, начни заново",
            uz="⚠️ Holat o'zgardi, qaytadan boshla",
        )

    @staticmethod
    def popup_active_tracks_block_action() -> str:
        return _t(
            ru="⚠️ Завершите активные действия",
            uz="⚠️ Faol harakatlarni yakunlang",
        )

    @staticmethod
    def popup_max_two_actions() -> str:
        return _t(
            ru="⚠️ Уже идут 2 действия — сначала заверши одно",
            uz="⚠️ Allaqachon 2 ta harakat bor — avval birini yakunlang",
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
    def popup_doctor_rejected() -> str:
        return _t(
            ru="⚠️ Врач отказал — действия заблокированы",
            uz="⚠️ Shifokor rad etdi — harakatlar bloklangan",
        )

    @staticmethod
    def popup_session_expired() -> str:
        """FSM data evicted (Redis TTL / restart) while the trainee was mid-flow.

        Shown when stage 2 (calendar pick) detects required FSM keys missing.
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
    def popup_dif_injected() -> str:
        return _t(
            ru="💉 Укол записан",
            uz="💉 Ukol yozildi",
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
