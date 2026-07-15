"""Doctor dialog UI strings. The doctor group renders hard-RU (force_ru), but the
bilingual rule holds (templates.md §11): every string is `_t(ru, uz)` with a UZ
mirror, dormant until a doctor surface ever flips language."""

from __future__ import annotations

from dataclasses import dataclass

from libs.core.i18n import _t


@dataclass(frozen=True, slots=True)
class DoctorDialogTemplates:
    """Bilingual strings for the doctor topic dialog."""

    @staticmethod
    def edit_hint() -> str:
        """✏️ toast: this composer is buttonless — a typed correction IS the edit."""
        return _t(
            ru="Просто напишите исправление сообщением",
            uz="Tuzatishni oddiy xabar bilan yozing",
        )

    @staticmethod
    def confirm_stale() -> str:
        """ф6 T15: the ✅ landed after new lines arrived — no ghost commit; the
        brain re-presents an updated confirm."""
        return _t(
            ru="Пришли новые сообщения — покажу обновлённое подтверждение",
            uz="Yangi xabarlar keldi — yangilangan tasdiqni ko'rsataman",
        )
