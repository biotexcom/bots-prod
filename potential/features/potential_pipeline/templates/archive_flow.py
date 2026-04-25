"""Bilingual templates for the archive flow (Phase S6 Phase 8).

Covers all trainee-facing strings for `[🗑 В архив]`:
  * Auto-criteria suggestion labels (age out of range, cesarean ≥2, no
    children, doctor-reject reuse).
  * Step-0 preconfirm prompt + manual fallback.
  * Inner text-input flow prompts/confirm/manual.
  * Final "В архиве" confirmation card.
  * Popups (already-archived, archive write failure).
"""

from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class ArchiveFlowTemplates:
    """All trainee-facing texts for the [🗑 В архив] flow."""

    # --- Step 0 -- preconfirm prompt ---

    @staticmethod
    def prompt_with_suggestions() -> str:
        return _t(
            ru="🗑 В архив?\n\nВозможные причины по данным:",
            uz="🗑 Arxivga?\n\nMa'lumotlar bo'yicha mumkin bo'lgan sabablar:",
        )

    @staticmethod
    def prompt_no_suggestions() -> str:
        return _t(
            ru="🗑 В архив?\n\nПо данным причин нет. Напиши причину.",
            uz="🗑 Arxivga?\n\nMa'lumotlar bo'yicha sabab yo'q. Sababni yozing.",
        )

    # --- Step 0 -- buttons ---

    @staticmethod
    def btn_manual() -> str:
        return _t(ru="✏️ Своя причина", uz="✏️ O'z sababim")

    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    # --- Auto-criteria suggestion labels ---

    @staticmethod
    def label_age(*, age: int) -> str:
        return _t(
            ru=f"✅ Возраст {age}",
            uz=f"✅ Yosh {age}",
        )

    @staticmethod
    def label_cesarean(*, count: int) -> str:
        return _t(
            ru=f"✅ Кесарево {count}",
            uz=f"✅ Kesarcha {count}",
        )

    @staticmethod
    def label_no_children() -> str:
        return _t(ru="✅ Нет детей", uz="✅ Bolalar yo'q")

    @staticmethod
    def label_doctor_reject_reused() -> str:
        return _t(
            ru="✅ Использовать причину врача",
            uz="✅ Shifokor sababidan foydalanish",
        )

    # --- Auto-criteria reason texts (persisted into event payload) ---

    @staticmethod
    def reason_age_ru(*, age: int) -> str:
        return f"Возраст {age} (допустимо 18–38)"

    @staticmethod
    def reason_age_uz(*, age: int) -> str:
        return f"Yosh {age} (ruxsat 18–38)"

    @staticmethod
    def reason_cesarean_ru(*, count: int) -> str:
        return f"Кесарево {count} (допустимо до 1)"

    @staticmethod
    def reason_cesarean_uz(*, count: int) -> str:
        return f"Kesarcha {count} (ruxsat 1 gacha)"

    @staticmethod
    def reason_no_children_ru() -> str:
        return "Нет детей (нужны дети)"

    @staticmethod
    def reason_no_children_uz() -> str:
        return "Bolalar yo'q (bolalar kerak)"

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
        return _t(
            ru=f'🗑 В архиве с {archived_iso}\nПричина: "{reason}"',
            uz=f'🗑 {archived_iso} dan arxivda\nSababi: "{reason}"',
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
