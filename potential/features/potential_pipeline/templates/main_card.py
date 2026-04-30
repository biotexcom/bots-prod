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
    @staticmethod
    def mode_in_program_banner(*, at_iso: str) -> str:
        return _t(
            ru=f"💉 В программе с {at_iso}",
            uz=f"💉 {at_iso} dan dasturda",
        )

    @staticmethod
    def mode_rejected_banner(*, at_iso: str, reason: str) -> str:
        # Phase S12 §4.5 — drop double emoji `🔴` → single `🔴`.
        return _t(
            ru=(f'🔴 Не подходит по анализам {at_iso}\n   Причина: "{reason}"'),
            uz=(f'🔴 Tahlillar bo\'yicha mos emas {at_iso}\n   Sababi: "{reason}"'),
        )

    @staticmethod
    def mode_not_joined_banner(*, at_iso: str, reason: str) -> str:
        # Phase S12 §4.5 — drop double emoji `🏁` → single `🏁`.
        return _t(
            ru=(f'🏁 Не попала в программу\nПричина: "{reason}"\nДата: {at_iso}'),
            uz=(f'🏁 Dasturga tushmagan\nSababi: "{reason}"\nSana: {at_iso}'),
        )

    @staticmethod
    def mode_other_active_banner(
        *,
        description: str,
        end_date_iso: str,
        overdue_days: int,
    ) -> str:
        """Mode 2 — `[💭 Другое]` track active. Hides Track A/B per spec.

        Renders one of:
          - in srok: `💭 {description} до DD.MM.YYYY`
          - overdue: `💭 {description} до DD.MM.YYYY — срок прошёл`
        """
        if overdue_days > 0:
            return _t(
                ru=f"💭 {description} до {end_date_iso} — срок прошёл",
                uz=f"💭 {description} {end_date_iso} gacha — muddat o'tdi",
            )
        return _t(
            ru=f"💭 {description} до {end_date_iso}",
            uz=f"💭 {description} {end_date_iso} gacha",
        )

    # --- Button labels (Phase S12 emoji palette: ⏳→🌙, 💭→🔖, 🏁→🎉) ---
    @staticmethod
    def btn_period() -> str:
        return _t(ru="🌙 Месячные", uz="🌙 Oylik")

    @staticmethod
    def btn_analyses() -> str:
        return _t(ru="🧪 Анализы", uz="🧪 Tahlillar")

    @staticmethod
    def btn_other() -> str:
        return _t(ru="🔖 Другое", uz="🔖 Boshqa")

    @staticmethod
    def btn_final() -> str:
        return _t(ru="🎉 Финал", uz="🎉 Yakun")

    @staticmethod
    def btn_history() -> str:
        return _t(ru="📜 История", uz="📜 Tarix")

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

    # --- Phase S12 T17 — drill-down `[⚡ Действия]` toggle button ---
    @staticmethod
    def btn_drill_actions() -> str:
        return _t(ru="⚡ Действия", uz="⚡ Harakatlar")

    @staticmethod
    def btn_drill_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    # --- Popups ---
    @staticmethod
    def popup_contact_not_found() -> str:
        return _t(
            ru="⚠️ Карточка не найдена — список обновлён",
            uz="⚠️ Karta topilmadi — ro'yxat yangilangan",
        )

    # --- Phase S5 mode-guard popups (cached-keyboard race protection) ---

    @staticmethod
    def popup_rejected_no_tracks() -> str:
        return _t(
            ru="⚠️ Девушка уже не подходит — треки недоступны",
            uz="⚠️ Qiz endi mos emas — treklar mavjud emas",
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

    @staticmethod
    def popup_history_empty() -> str:
        return _t(
            ru="⚠️ История пустая — нет событий для показа",
            uz="⚠️ Tarix bo'sh — ko'rsatish uchun voqealar yo'q",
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
            ru="✅ Попала в программу",
            uz="✅ Dasturga tushdi",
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
    def popup_session_expired() -> str:
        """FSM data evicted (Redis TTL / restart) while the trainee was mid-flow.

        Shown when stage 2 (calendar pick) detects required FSM keys missing.
        """
        return _t(
            ru="⚠️ Сессия истекла, начни заново",
            uz="⚠️ Sessiya tugadi, qaytadan boshla",
        )
