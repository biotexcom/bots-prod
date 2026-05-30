"""Archive-history card block templates (AD3 §3)."""

from __future__ import annotations

from datetime import datetime

from libs.i18n import _t


class ArchiveHistoryTemplates:
    """Bilingual archive-history block at the bottom of the обзвон card."""

    @staticmethod
    def archive_block(reason: str, archived_at: datetime, count: int) -> str:
        """Header line (with count when >1) + one newest-reason line.

        reason is the already-mapped short bilingual label (caller maps it).
        """
        date_str = archived_at.strftime("%d.%m.%Y")
        if count > 1:
            header = _t(
                ru=f"🗂 Ранее была в архиве ({count} раз)",
                uz=f"🗂 Avval arxivda bo‘lgan ({count} marta)",
            )
        else:
            header = _t(
                ru="🗂 Ранее была в архиве",
                uz="🗂 Avval arxivda bo‘lgan",
            )
        return f"{header}\n▍ {date_str} — {reason}"
