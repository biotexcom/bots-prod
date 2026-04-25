"""Bilingual templates for the [↩️ В обзвон] callback flow (Phase S6 Phase 9).

Covers all trainee-facing strings:
  * Step-0 preconfirm prompt (with / without history suggestion).
  * Step-0 button labels (manual, cancel).
  * Inner text-input flow prompts/confirm/manual.
  * Final "Вернули в обзвон" confirmation card.
  * Popup blocking [↩️ В обзвон] when card is in REJECTED mode.

`Suggestion`-shaped step-0 wording lives in `prompt_text(suggestion)` which
renders the "Последняя причина" line when a history suggestion is present and
falls back to a "Причин в истории нет" prompt when it isn't.
"""

from __future__ import annotations

from dataclasses import dataclass

from libs.flows.preconfirm import Suggestion
from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class CallbackFlowTemplates:
    """All trainee-facing texts for the [↩️ В обзвон] flow."""

    # --- Step 0 -- preconfirm prompt ---

    @staticmethod
    def prompt_text(suggestion: Suggestion | None) -> str:
        """Top text of step 0; embeds the history reason when present.

        Per `callback-flow.md` §"Шаг 1 — выбор причины":
          * Случай A (suggestion present): prompt the trainee to reuse the
            previous cancel reason.
          * Случай B (no suggestion): tell the trainee no history exists and
            invite manual input.
        """
        if suggestion is None:
            return _t(
                ru="↩️ Вернуть в обзвон?\n\nПричин в истории нет. Напиши причину.",
                uz=(
                    "↩️ Qo'ng'iroqlarga qaytarilsinmi?\n\n"
                    "Tarixda sabab yo'q. Sababni yozing."
                ),
            )
        return _t(
            ru=(f'↩️ Вернуть в обзвон?\n\nПоследняя причина: "{suggestion.reason_ru}"'),
            uz=(
                "↩️ Qo'ng'iroqlarga qaytarilsinmi?\n\n"
                f'Oxirgi sabab: "{suggestion.reason_uz}"'
            ),
        )

    # --- Step 0 -- buttons ---

    @staticmethod
    def manual_button_label() -> str:
        return _t(ru="✏️ Своя причина", uz="✏️ O'z sababim")

    @staticmethod
    def btn_cancel_label() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    @staticmethod
    def btn_use_history_label(suggestion: Suggestion) -> str:
        """Label of the [✅ Использовать эту причину] button.

        The history reason text is shown in the `prompt_text`, not the button,
        per `callback-flow.md` Случай A — the button stays a short verb.
        """
        # Suggestion is consumed by the caller for FSM persistence; we keep
        # the button label fixed so the layout stays predictable across the
        # 6 eligible cancel-event sources.
        _ = suggestion
        return _t(
            ru="✅ Использовать эту причину",
            uz="✅ Shu sababdan foydalanish",
        )

    # --- Inner text-input flow prompts ---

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
        """Body of the post-save confirmation card.

        Per `callback-flow.md` §"Финал — карточка 'В обзвоне'":
          * Header line with returned_at date.
          * Reason quoted on its own line.
          * "Перезвонят после" line with available_from date.
        """
        return _t(
            ru=(
                f"↩️ Вернули в обзвон {returned_at_iso}\n"
                f'Причина: "{reason}"\n'
                f"Перезвонят после: {available_from_iso}"
            ),
            uz=(
                f"↩️ {returned_at_iso} sanasida qo'ng'iroqlarga qaytarildi\n"
                f'Sababi: "{reason}"\n'
                f"Qayta qo'ng'iroq: {available_from_iso} dan keyin"
            ),
        )

    @staticmethod
    def btn_back_to_list() -> str:
        return _t(ru="◀ К списку", uz="◀ Ro'yxatga qaytish")

    # --- Popups ---

    @staticmethod
    def popup_blocked_by_rejected() -> str:
        """Tap on [↩️ В обзвон] while card.mode == REJECTED.

        Per `callback-flow.md` §"Правила": doctor reject is archive-only;
        return-to-queue is forbidden. Bilingual, ≤200 chars.
        """
        return _t(
            ru="⚠️ Нельзя вернуть — врач запретил, только в архив",
            uz="⚠️ Qaytarib bo'lmaydi — shifokor taqiqlagan, faqat arxivga",
        )

    @staticmethod
    def popup_save_failed_retry() -> str:
        """Toast on `CallbackQueueWriteError` from the service."""
        return _t(
            ru="⚠️ Сохранение не удалось, повтори",
            uz="⚠️ Saqlash bo'lmadi, qayta urin",
        )
