"""HistoryEntry — one line of a number's past, as the add screen shows it."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Final

from libs.models.trash_reasons import PipelineTrashReason


class HistoryEntryKind(StrEnum):
    """What the entry says happened, which decides how it renders."""

    DISPOSITION = "disposition"  # 👎 Не интересно / 👨 Мужчина
    ARCHIVE_CRITERIA = "archive_criteria"  # 👴 / ✂️ / 👶
    ARCHIVE_TEXT = "archive_text"
    ARCHIVE_BARE = "archive_bare"  # defensive: archive row, no event


# LOCKED §11 — the WHOLE inclusion list. Only these three trash reasons reach
# the screen: the two обзвон dispositions where somebody actually SPOKE to her,
# and the pipeline archive. Everything else (returns to the queue, and every
# not-reached disposition — no answer, busy, phone off, unavailable, blocked,
# does not exist, misdialled, not talked, no audio) tells the manager nothing
# and would bury the block; it is excluded in SQL, so it can never leak in.
HISTORY_TRASH_REASONS: Final[frozenset[str]] = frozenset(
    {
        "rejected",
        "wrong_gender",
        PipelineTrashReason.ARCHIVED_BY_MANAGER.value,
    }
)


@dataclass(frozen=True, slots=True)
class HistoryEntry:
    """One past event on a number, oldest first in the rendered block.

    `happened_at` is the trash row's `trashed_at` (tz-aware UTC, rendered in
    Tashkent). A row without one cannot be dated and never enters the query.
    `disposition` carries the raw обзвон enum value so the renderer can reuse
    DispositionTemplates instead of retyping the Russian; it is None for an
    archive. `full_ru` / `full_uz` come from the archive event itself and are
    already bilingual on every production row.
    """

    happened_at: datetime
    kind: HistoryEntryKind
    disposition: str | None
    criteria: tuple[str, ...]
    full_ru: str
    full_uz: str

    def __post_init__(self) -> None:
        # The renderer reads criteria[0] / disposition unguarded for these
        # kinds — a second producer must not be able to build a crasher.
        if self.kind is HistoryEntryKind.ARCHIVE_CRITERIA and not self.criteria:
            msg = "ARCHIVE_CRITERIA entry with empty criteria"
            raise ValueError(msg)
        if self.kind is HistoryEntryKind.DISPOSITION and self.disposition is None:
            msg = "DISPOSITION entry without a disposition"
            raise ValueError(msg)
