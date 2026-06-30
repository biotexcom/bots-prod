"""Archive-history card block — resolves a description, emits expandable HTML."""

from __future__ import annotations

from html import escape

from apps.call_bot.features.trainee.templates import DispositionTemplates
from apps.call_bot.features.trainee.templates.archive import ArchiveHistoryTemplates
from apps.call_bot.models.archive_history import ArchiveHistory
from apps.call_bot.models.enums import TRASH_DISPOSITIONS
from libs.core.i18n import _lang_var, _t

# trash_reason is the raw disposition VALUE (one of TRASH_DISPOSITIONS) or the
# literal "dead_number" (call_service). DispositionTemplates.selected_text maps
# a known disposition to its short bilingual label; gate on the known set and
# fall back to «архив». Append-only: never drop a key (database.md).
_KNOWN_REASONS = {d.value for d in TRASH_DISPOSITIONS}


def _disposition_label(raw_reason: str) -> str:
    """obzvon fallback: stored trash_reason → short bilingual label; «архив»."""
    if raw_reason in _KNOWN_REASONS:
        return DispositionTemplates.selected_text(raw_reason)
    if raw_reason == "dead_number":
        return _t(ru="мёртвый номер", uz="ishlamaydigan raqam")
    return _t(ru="архив", uz="arxiv")


def _resolve_description(archive: ArchiveHistory) -> str:
    """Latest-archive description by priority.

    1. Потенциальные event present + free text → that text (lang pick + fallback).
    2. event present but no free text → short reason_code label.
    3. no event (archived from обзвон) → disposition label / dead_number / архив.
    """
    if archive.reason_code is not None:
        lang = _lang_var.get()
        picked = archive.full_uz if lang == "uz" else archive.full_ru
        if not picked:
            picked = archive.full_ru if lang == "uz" else archive.full_uz
        if picked:
            return picked
        return ArchiveHistoryTemplates.reason_code_label(archive.reason_code)
    return _disposition_label(archive.reason)


def render_trash_block(archive: ArchiveHistory | None) -> str:
    """Render the archive-history block, or '' when there is no archive record."""
    if archive is None:
        return ""
    description = escape(_resolve_description(archive))
    return ArchiveHistoryTemplates.archive_block(
        description=description,
        archived_at=archive.archived_at,
        count=archive.count,
    )
