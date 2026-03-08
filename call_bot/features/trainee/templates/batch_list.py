"""Batch list window templates."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class BatchListTemplates:
    """Texts for batch list window."""

    @staticmethod
    def batch_header(*, count: int, processed: int) -> str:
        return _t(
            ru=f"\U0001f4cb Контакты для обзвона ({processed}/{count} обработано):",
            uz=(
                f"\U0001f4cb Qo'ng'iroq uchun kontaktlar"
                f" ({processed}/{count} qayta ishlangan):"
            ),
        )

    @staticmethod
    def batch_empty() -> str:
        return _t(
            ru="\u2705 Нет контактов для обзвона. Все контакты обработаны!",
            uz=(
                "\u2705 Qo'ng'iroq uchun kontaktlar yo'q."
                " Barcha kontaktlar qayta ishlangan!"
            ),
        )

    @staticmethod
    def status_icon(unitalk_state: str | None, *, retry_count: int = 0) -> str:
        """Map unitalk_state + retry_count to status emoji.

        ⬜ — not called yet (unitalk_state is None)
        ✅ — reached (ANSWER)
        🔄 — needs retry (NOANSWER/BUSY/FAIL, retry_count=0)
        📵 — not reached, limit exhausted (retry_count>=1, WRONG_PHONE, unknown)
        """
        if unitalk_state is None:
            return "\u2b1c"
        if unitalk_state == "ANSWER":
            return "\u2705"
        if unitalk_state in ("NOANSWER", "BUSY", "FAIL") and retry_count == 0:
            return "\U0001f504"
        return "\U0001f4f5"

    @staticmethod
    def btn_new_batch() -> str:
        return _t(
            ru="🔄 Новый список",
            uz="🔄 Yangi ro'yxat",
        )
