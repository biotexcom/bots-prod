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
        return _t(
            ru=(f'🧪🔴 Не подходит по анализам {at_iso}\n   Причина: "{reason}"'),
            uz=(f'🧪🔴 Tahlillar bo\'yicha mos emas {at_iso}\n   Sababi: "{reason}"'),
        )

    @staticmethod
    def mode_not_joined_banner(*, at_iso: str, reason: str) -> str:
        return _t(
            ru=(f'🏁❌ Не попала в программу\nПричина: "{reason}"\nДата: {at_iso}'),
            uz=(f'🏁❌ Dasturga tushmagan\nSababi: "{reason}"\nSana: {at_iso}'),
        )

    # --- Button labels (all 8 + back) ---
    @staticmethod
    def btn_period() -> str:
        return _t(ru="⏳ Месячные", uz="⏳ Oylik")

    @staticmethod
    def btn_analyses() -> str:
        return _t(ru="🧪 Анализы", uz="🧪 Tahlillar")

    @staticmethod
    def btn_other() -> str:
        return _t(ru="💭 Другое", uz="💭 Boshqa")

    @staticmethod
    def btn_final() -> str:
        return _t(ru="🏁 Финал", uz="🏁 Yakun")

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

    # --- Popups ---
    @staticmethod
    def popup_feature_in_development() -> str:
        return _t(
            ru="⚠️ Функция в разработке",
            uz="⚠️ Funksiya ishlanmoqda",
        )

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

    @staticmethod
    def popup_archive_coming_soon() -> str:
        return _t(
            ru="🛠 Архив — скоро",
            uz="🛠 Arxiv — tez orada",
        )

    @staticmethod
    def popup_history_coming_soon() -> str:
        return _t(
            ru="🛠 История — скоро",
            uz="🛠 Tarix — tez orada",
        )
