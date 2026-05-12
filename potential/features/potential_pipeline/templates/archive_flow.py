"""Bilingual templates for the archive flow (S17a).

Covers all trainee-facing strings for `[🗑 В архив]`:
  * S17a 6-button preconfirm grid labels + red-button popups.
  * Simplified auto-criteria reason texts (just noun, no numbers).
  * Confirmation card (Yes/No).
  * Inner text-input flow prompts/confirm/manual.
  * Final "В архиве" confirmation card.
  * Popups (already-archived, archive write failure).
"""

from __future__ import annotations

import html as _html
from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class ArchiveFlowTemplates:
    """All trainee-facing texts for the [🗑 В архив] flow."""

    # --- S17a 6-button labels (design §2) ---

    @staticmethod
    def label_ready_reason() -> str:
        return _t(ru="📋 Готовая", uz="📋 Tayyor")

    @staticmethod
    def label_custom_reason() -> str:
        return _t(ru="✏️ Своя", uz="✏️ O'zimning")

    @staticmethod
    def label_age() -> str:
        return _t(ru="👴 Возраст", uz="👴 Yosh")

    @staticmethod
    def label_cesarean() -> str:
        return _t(ru="✂️ Кесарево", uz="✂️ Kesarcha")

    @staticmethod
    def label_no_children() -> str:
        return _t(ru="👶 Без детей", uz="👶 Bolalar yo'q")

    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    # --- Simplified reason texts (persisted into event payload, S17a §6) ---

    @staticmethod
    def reason_age_ru() -> str:
        return "Возраст"

    @staticmethod
    def reason_age_uz() -> str:
        return "Yosh"

    @staticmethod
    def reason_cesarean_ru() -> str:
        return "Кесарево"

    @staticmethod
    def reason_cesarean_uz() -> str:
        return "Kesarcha"

    @staticmethod
    def reason_no_children_ru() -> str:
        return "Без детей"

    @staticmethod
    def reason_no_children_uz() -> str:
        return "Bolalar yo'q"

    # --- Red-button popups (S17a design §2) ---

    @staticmethod
    def popup_no_ready_reason() -> str:
        return _t(
            ru="⚠️ Нет готовой причины в истории",
            uz="⚠️ Tarixda tayyor sabab yo'q",
        )

    @staticmethod
    def popup_age_normal() -> str:
        return _t(ru="⚠️ Возраст в норме", uz="⚠️ Yosh me'yorda")

    @staticmethod
    def popup_cesarean_low() -> str:
        return _t(
            ru="⚠️ Меньше 2 кесаревых",
            uz="⚠️ 2 ta kesarchadan kam",
        )

    @staticmethod
    def popup_has_children() -> str:
        return _t(ru="⚠️ Есть дети", uz="⚠️ Bolalari bor")

    # --- S17a preconfirm prompt ---

    @staticmethod
    def preconfirm_prompt() -> str:
        return _t(
            ru="🗑 Архив\n\nВыбери причину:",
            uz="🗑 Arxiv\n\nSababni tanlang:",
        )

    # --- S17a confirmation card (design §7) ---

    @staticmethod
    def confirmation_prompt() -> str:
        return _t(
            ru="🗑 Архивировать?",
            uz="🗑 Arxivlanadimi?",
        )

    @staticmethod
    def btn_confirm_yes() -> str:
        return _t(ru="✅ Да", uz="✅ Ha")

    @staticmethod
    def btn_confirm_no() -> str:
        return _t(ru="❌ Нет", uz="❌ Yo'q")

    # --- Inner text-input flow prompts ---

    @staticmethod
    def text_prompt() -> str:
        return _t(ru="🗑 В архив\n\nНапиши причину", uz="🗑 Arxivga\n\nSababni yozing")

    @staticmethod
    def text_confirm(*, original: str, normalized: str) -> str:
        return _t(
            ru=(
                "🗑 В архив\n\n"
                f"Ты написала: {original}\n"
                f"Исправил: {normalized}\n\n"
                "Так правильно?"
            ),
            uz=(
                "🗑 Arxivga\n\n"
                f"Yozdingiz: {original}\n"
                f"To'g'irladim: {normalized}\n\n"
                "Shunday to'g'rimi?"
            ),
        )

    @staticmethod
    def text_llm_failed(*, original: str) -> str:
        return _t(
            ru=(
                "🗑 В архив\n\n"
                f'Твой текст: "{original}"\n\n'
                "⚠️ Не получилось обработать автоматически — проверь и подтверди."
            ),
            uz=(
                "🗑 Arxivga\n\n"
                f'Matningiz: "{original}"\n\n'
                "⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang."
            ),
        )

    @staticmethod
    def text_manual_prompt() -> str:
        return _t(
            ru="🗑 В архив\n\nНапиши своими словами как правильно",
            uz="🗑 Arxivga\n\nO'z so'zlaringiz bilan to'g'ri yozing",
        )

    @staticmethod
    def btn_save() -> str:
        return _t(ru="✅ Сохранить", uz="✅ Saqlash")

    @staticmethod
    def btn_edit() -> str:
        return _t(ru="✏️ Исправить", uz="✏️ To'g'irlash")

    # --- Final confirmation card ("В архиве") ---

    @staticmethod
    def confirm_card(*, archived_iso: str, reason: str) -> str:
        escaped = _html.escape(reason)
        bq = "<blockquote expandable>"
        return _t(
            ru=f"🗑 В архиве с {archived_iso}\n{bq}{escaped}</blockquote>",
            uz=f"🗑 {archived_iso} dan arxivda\n{bq}{escaped}</blockquote>",
        )

    @staticmethod
    def btn_back_to_list() -> str:
        return _t(ru="◀ К списку", uz="◀ Ro'yxatga qaytish")

    # --- Popups ---

    @staticmethod
    def popup_already_archived() -> str:
        return _t(
            ru="⚠️ Уже в архиве",
            uz="⚠️ Allaqachon arxivda",
        )

    @staticmethod
    def popup_archive_failed() -> str:
        return _t(
            ru="⚠️ Не получилось архивировать — попробуй ещё раз",
            uz="⚠️ Arxivlashning iloji bo'lmadi — qayta urinib ko'ring",
        )
