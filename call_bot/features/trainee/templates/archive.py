"""Archive-history card block templates (AD3 §3; expandable reason)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from libs.i18n import _t


class ArchiveHistoryTemplates:
    """Bilingual archive-history block at the bottom of the обзвон card."""

    @staticmethod
    def archive_block(description: str, archived_at: datetime, count: int) -> str:
        """Header line (with count when >1) + an expandable «date — description».

        `description` is the already-mapped, already-HTML-escaped text (the
        caller resolves and escapes it). The `<blockquote expandable>` tags are
        emitted raw — the bot renders with parse_mode=HTML globally.
        """
        date_str = archived_at.strftime("%d.%m.%Y")
        if count > 1:
            header = _t(
                ru=f"🗑 Ранее была в архиве ({count} раз)",
                uz=f"🗑 Avval arxivda bo‘lgan ({count} marta)",
            )
        else:
            header = _t(
                ru="🗑 Ранее была в архиве",
                uz="🗑 Avval arxivda bo‘lgan",
            )
        body = f"<blockquote expandable>{date_str} — {description}</blockquote>"
        return f"{header}\n{body}"

    @staticmethod
    def reason_code_label(reason_code: str) -> str:
        """Short bilingual label for a Потенциальные `reason_code`.

        Used only when the event carries no free text (e.g. auto_criteria).
        Append-only: never drop a key (database.md backward-read rule).
        """
        fn = _REASON_CODE_LABELS.get(reason_code)
        return fn() if fn else _t(ru="архив", uz="arxiv")


_REASON_CODE_LABELS: dict[str, Callable[[], str]] = {
    "auto_criteria": lambda: _t(
        ru="не подходит по критериям", uz="mezonlarga mos kelmaydi"
    ),
    "doctor_reject_reused": lambda: _t(ru="отказ врача", uz="shifokor rad etdi"),
    "manager_custom": lambda: _t(ru="решение менеджера", uz="menejer qarori"),
}
