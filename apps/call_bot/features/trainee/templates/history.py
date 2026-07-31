"""The «♻️ История» block — one accordion holding a number's whole past.

Shape is the owner's, 2026-07-30: outside the block there is nothing but the
header; every entry, reason texts included, lives inside a SINGLE
`<blockquote expandable>`; dates are bold because they are the eye's anchor; a
blank line separates entries so long reasons do not run together.

Stored reason texts cross `md_to_telegram_html` and nothing else — it escapes
the whole string first and only then emits its own tags, so a reason written by
a doctor, a manager or the brain can never break the message with a stray `<`.
The single-argument form is deliberate: it is the only signature that exists on
both branches. The caller MUST send with `parse_mode="HTML"`.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Final

from apps.call_bot.features.trainee.templates.disposition import DispositionTemplates
from apps.call_bot.models.history_entry import HistoryEntry, HistoryEntryKind
from libs.core.date_format import format_day_month_year
from libs.core.i18n import _lang_var, _t
from libs.core.timezone import TASHKENT
from libs.telegram.markdown_html import md_to_telegram_html

# Telegram's own cap is 4096; the block never grows past this so the screen
# always has room for its keyboard and any line the caller puts around it.
HISTORY_MAX_CHARS: Final = 4000

_TRIM_MARK: Final = "…"


@dataclass(frozen=True, slots=True)
class HistoryTemplates:
    """Fixed labels of the history block (LOCKED §13 — every one bilingual)."""

    @staticmethod
    def header() -> str:
        """The one line outside the accordion. No count — the owner said so."""
        return _t(ru="♻️ История", uz="♻️ Tarix")

    @staticmethod
    def archive_prefix() -> str:
        """What an archive entry starts with, before its criterion or reason."""
        return _t(ru="🗑 Архив", uz="🗑 Arxiv")

    @staticmethod
    def criterion(code: str) -> str:
        """«🗑 Архив: возраст» — the archive-flow vocabulary, not a second dialect.

        An unrecognised code (a criterion added later) degrades to the bare
        prefix rather than printing a raw code at the manager.
        """
        label = _CRITERION_LABELS.get(code)
        if label is None:
            return HistoryTemplates.archive_prefix()
        return f"{HistoryTemplates.archive_prefix()}: {label()}"


# Keys are the codes `archive_flow._criteria_list` actually persists.
_CRITERION_LABELS: Final[dict[str, Callable[[], str]]] = {
    "age_out_of_range": lambda: _t(ru="возраст", uz="yosh"),
    "cesarean_too_many": lambda: _t(ru="кесаревы", uz="kesarcha"),
    "no_children": lambda: _t(ru="нет детей", uz="bolalar yo'q"),
}


def _reason_text(entry: HistoryEntry) -> str:
    """The reason in the reader's language, falling back across languages."""
    if _lang_var.get() == "uz":
        return entry.full_uz or entry.full_ru
    return entry.full_ru or entry.full_uz


def _entry_lines(entry: HistoryEntry) -> str:
    """One entry: a bold date, an em-dash, then what happened."""
    day = format_day_month_year(entry.happened_at.astimezone(TASHKENT).date())
    date = f"<b>{day}</b>"
    if entry.kind is HistoryEntryKind.DISPOSITION:
        label = DispositionTemplates.selected_text(entry.disposition or "")
        return f"{date} — {label}"
    if entry.kind is HistoryEntryKind.ARCHIVE_CRITERIA:
        return f"{date} — {HistoryTemplates.criterion(entry.criteria[0])}"
    if entry.kind is HistoryEntryKind.ARCHIVE_TEXT:
        reason = md_to_telegram_html(_reason_text(entry))
        return f"{date} — {HistoryTemplates.archive_prefix()}: {reason}"
    return f"{date} — {HistoryTemplates.archive_prefix()}"


def _assemble(header: str, bodies: Sequence[str], *, trimmed: bool) -> str:
    inside = "\n\n".join(bodies)
    if trimmed:
        inside = f"{_TRIM_MARK}\n{inside}"
    return f"{header}\n<blockquote expandable>{inside}</blockquote>"


def render_history_block(entries: Sequence[HistoryEntry]) -> str:
    """Header line + ONE <blockquote expandable> holding every entry.

    Oldest first. When the assembled HTML would exceed HISTORY_MAX_CHARS the
    OLDEST entries are dropped and a literal `…` line opens the block, so the
    newest — the one that decides what the manager does now — always survives.
    Returns "" for a number with no past, so the caller can simply not render it.
    """
    if not entries:
        return ""
    header = HistoryTemplates.header()
    bodies = [_entry_lines(e) for e in entries]
    if len(_assemble(header, bodies, trimmed=False)) <= HISTORY_MAX_CHARS:
        return _assemble(header, bodies, trimmed=False)
    kept = list(bodies)
    while len(kept) > 1 and len(_assemble(header, kept, trimmed=True)) > (
        HISTORY_MAX_CHARS
    ):
        kept.pop(0)
    return _assemble(header, kept, trimmed=True)
