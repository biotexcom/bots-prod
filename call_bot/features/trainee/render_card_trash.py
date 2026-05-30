"""Archive-history card block — maps raw trash_reason to a short label (AD3)."""

from __future__ import annotations

from html import escape

from call_bot.features.trainee.templates import DispositionTemplates
from call_bot.features.trainee.templates.archive import ArchiveHistoryTemplates
from call_bot.models.archive_history import ArchiveHistory
from call_bot.models.enums import TRASH_DISPOSITIONS
from libs.i18n import _t

# trash_reason is stored as the raw disposition VALUE string
# (disposition_service: trash_reason=disposition) — one of TRASH_DISPOSITIONS
# (wrong_number, not_exists, wrong_gender, rejected) — or the literal
# "dead_number" (call_service). DispositionTemplates.selected_text(value) maps a
# disposition value to its short bilingual label (returns the input unchanged
# for unknown values), so we gate on the known set and fall back to «архив».
# Append-only: never drop a key (database.md backward-read rule).
_KNOWN_REASONS = {d.value for d in TRASH_DISPOSITIONS}


def _reason_label(raw_reason: str) -> str:
    """Map a stored trash_reason to a short bilingual label; «архив» fallback."""
    if raw_reason in _KNOWN_REASONS:
        return DispositionTemplates.selected_text(raw_reason)
    if raw_reason == "dead_number":
        return _t(ru="мёртвый номер", uz="ishlamaydigan raqam")
    return _t(ru="архив", uz="arxiv")


def render_trash_block(archive: ArchiveHistory | None) -> str:
    """Render the archive-history block, or '' when there is no archive record."""
    if archive is None:
        return ""
    label = escape(_reason_label(archive.reason))
    return ArchiveHistoryTemplates.archive_block(
        reason=label,
        archived_at=archive.archived_at,
        count=archive.count,
    )
