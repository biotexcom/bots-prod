"""Lab dialog templates (1d Task 15). The lab group is hard-UZ (`force_uz`),
but every string stays a `_t(ru, uz)` pair per templates.md §11."""

from __future__ import annotations

from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class LabDialogTemplates:
    @staticmethod
    def edit_hint() -> str:
        # ✏️ on the confirm: the composer is buttonless — a typed correction
        # IS the edit (the engine strips the stale confirm keyboard itself).
        return _t(
            ru="Просто напишите исправление сообщением",
            uz="Tuzatishni oddiy xabar bilan yozing",
        )

    @staticmethod
    def commit_failed() -> str:
        return _t(
            ru="⚠️ Не получилось сохранить ответ — попробуйте ✅ ещё раз",
            uz="⚠️ Javobni saqlab bo'lmadi — ✅ ni yana bosing",
        )

    @staticmethod
    def confirm_stale() -> str:
        """ф6 T15: the ✅ landed after new lines arrived — no ghost commit; the
        brain re-presents an updated confirm."""
        return _t(
            ru="Пришли новые сообщения — покажу обновлённое подтверждение",
            uz="Yangi xabarlar keldi — yangilangan tasdiqni ko'rsataman",
        )
