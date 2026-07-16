"""Lab dialog templates (1d Task 15). The lab group is hard-UZ (`force_uz`),
but every string stays a `_t(ru, uz)` pair per templates.md §11."""

from __future__ import annotations

from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class LabDialogTemplates:
    @staticmethod
    def commit_failed() -> str:
        return _t(
            ru="⚠️ Не получилось сохранить ответ — попробуйте ✅ ещё раз",
            uz="⚠️ Javobni saqlab bo'lmadi — ✅ ni yana bosing",
        )
