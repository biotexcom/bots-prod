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
