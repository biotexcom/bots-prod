"""Trash reasons written by the PIPELINE side (LOCKED §21).

`apps.call_bot.models.enums.TrashReason` is what a TRAINEE presses in обзвон and
stays untouched (five values; `dead_number` still maps in the trash-block
renderer). This enum is what the SYSTEM writes when a girl leaves
Потенциальные. The two are combined only where a check needs both — today
`HISTORY_TRASH_REASONS` in the call_bot history query. Origin is why they
differ, and the stored word already says which side wrote it, so the trash
column stays one text column with no migration.

`duplicate` is deliberately NOT declared: production job A deletes all 12 rows
carrying it and no writer will ever emit it again.
"""

from __future__ import annotations

from enum import StrEnum


class PipelineTrashReason(StrEnum):
    """Why Потенциальные moved a girl to trash."""

    ARCHIVED_BY_MANAGER = "archived_by_manager"
