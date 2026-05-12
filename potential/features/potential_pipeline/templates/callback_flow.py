"""Bilingual templates for the [↩️ В обзвон] callback flow (S17b).

Covers all trainee-facing strings:
  * S17b 3-button preconfirm grid labels + red-button popup.
  * Confirmation card (Yes/No).
  * Inner text-input flow prompts/confirm/manual.
  * Final "Вернули в обзвон" confirmation card.
  * Popup blocking [↩️ В обзвон] when card is in REJECTED mode.
"""

from __future__ import annotations

import html as _html
from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class CallbackFlowTemplates:
    """All trainee-facing texts for the [↩️ В обзвон] flow."""

    # --- S17b 3-button preconfirm grid labels (design §3) ---

    @staticmethod
    def label_ready_reason() -> str:
        return _t(ru="📋 Готовая", uz="📋 Tayyor")

    @staticmethod
    def label_custom_reason() -> str:
        return _t(ru="✏️ Своя", uz="✏️ O'zimning")

    @staticmethod
    def btn_cancel_label() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    # --- S17b preconfirm prompt ---

    @staticmethod
    def preconfirm_prompt() -> str:
        return _t(
            ru="↩️ В обзвон\n\nВыбери причину:",
            uz="↩️ Qo'ng'iroqlarga\n\nSababni tanlang:",
        )

    # --- S17b red-button popup ---

    @staticmethod
    def popup_no_ready_reason() -> str:
        return _t(
            ru="⚠️ Нет готовой причины в истории",
            uz="⚠️ Tarixda tayyor sabab yo'q",
        )

    # --- S17b confirmation card (design §7) ---

    @staticmethod
    def confirmation_prompt() -> str:
        return _t(
            ru="↩️ Вернуть в обзвон?",
            uz="↩️ Qo'ng'iroqlarga qaytarilsinmi?",
        )

    @staticmethod
    def btn_confirm_yes() -> str:
        return _t(ru="✅ Да", uz="✅ Ha")

    @staticmethod
    def btn_confirm_no() -> str:
        return _t(ru="❌ Нет", uz="❌ Yo'q")

    # --- Inner text-input flow prompts (kept from S6/S12) ---

    @staticmethod
    def text_prompt() -> str:
        return _t(
            ru="↩️ В обзвон\n\nНапиши причину",
            uz="↩️ Qo'ng'iroqlarga\n\nSababni yozing",
        )

    @staticmethod
    def text_confirm(*, original: str, normalized: str) -> str:
        return _t(
            ru=(
                "↩️ В обзвон\n\n"
                f"Ты написала: {original}\n"
                f"Исправил: {normalized}\n\n"
                "Так правильно?"
            ),
            uz=(
                "↩️ Qo'ng'iroqlarga\n\n"
                f"Yozdingiz: {original}\n"
                f"To'g'irladim: {normalized}\n\n"
                "Shunday to'g'rimi?"
            ),
        )

    @staticmethod
    def text_llm_failed(*, original: str) -> str:
        return _t(
            ru=(
                "↩️ В обзвон\n\n"
                f'Твой текст: "{original}"\n\n'
                "⚠️ Не получилось обработать автоматически — проверь и подтверди."
            ),
            uz=(
                "↩️ Qo'ng'iroqlarga\n\n"
                f'Matningiz: "{original}"\n\n'
                "⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang."
            ),
        )

    @staticmethod
    def text_manual_prompt() -> str:
        return _t(
            ru="↩️ В обзвон\n\nНапиши своими словами как правильно",
            uz="↩️ Qo'ng'iroqlarga\n\nO'z so'zlaringiz bilan to'g'ri yozing",
        )

    @staticmethod
    def btn_save() -> str:
        return _t(ru="✅ Сохранить", uz="✅ Saqlash")

    @staticmethod
    def btn_edit() -> str:
        return _t(ru="✏️ Исправить", uz="✏️ To'g'irlash")

    # --- Final confirmation card ("Вернули в обзвон") ---

    @staticmethod
    def confirm_card_text(
        *,
        reason: str,
        available_from_iso: str,
        returned_at_iso: str,
    ) -> str:
        escaped = _html.escape(reason)
        return _t(
            ru=(
                f"↩️ Вернули в обзвон {returned_at_iso}\n"
                f"📅 {available_from_iso}\n"
                f"<blockquote expandable>{escaped}</blockquote>"
            ),
            uz=(
                f"↩️ {returned_at_iso} sanasida qo'ng'iroqlarga qaytarildi\n"
                f"📅 {available_from_iso}\n"
                f"<blockquote expandable>{escaped}</blockquote>"
            ),
        )

    @staticmethod
    def btn_back_to_list() -> str:
        return _t(ru="◀ К списку", uz="◀ Ro'yxatga qaytish")

    # --- Popups ---

    @staticmethod
    def popup_blocked_by_rejected() -> str:
        return _t(
            ru="⚠️ Нельзя вернуть — врач запретил, только в архив",
            uz="⚠️ Qaytarib bo'lmaydi — shifokor taqiqlagan, faqat arxivga",
        )

    @staticmethod
    def popup_save_failed_retry() -> str:
        return _t(
            ru="⚠️ Сохранение не удалось, повтори",
            uz="⚠️ Saqlash bo'lmadi, qayta urin",
        )
