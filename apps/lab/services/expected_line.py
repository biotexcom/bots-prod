"""The lab ОЖИДАЕТСЯ line (ф6 §4.11): a one-line «what we're waiting for»
fragment joined into the lab topic dialog's first-turn prompt — the send's
still-empty panel slots, plus the owner's «идёт пачка» heuristic when the last
file landed recently. Pure; empty inputs → "" (the caller omits the line)."""

from __future__ import annotations

from datetime import datetime

from apps.lab.features.board.panels import panel_items
from apps.lab.models.snapshot import LabSnapshot
from libs.core.i18n import _plural_ru

# The last file landed under this long ago → the operator is likely mid-batch,
# so more files are coming (owner heuristic, code-only threshold).
_BATCH_HEURISTIC_S = 600


def build_expected_line(
    *,
    empty_slot_labels: tuple[str, ...] = (),
    last_file_age_s: int | None = None,
) -> str:
    """Compose the lab ОЖИДАЕТСЯ line from the still-empty panel slots and the
    «идёт пачка» freshness heuristic on the last file."""
    parts: list[str] = []
    if empty_slot_labels:
        n = len(empty_slot_labels)
        noun = _plural_ru(n, "слот", "слота", "слотов")
        parts.append(f"пусто ещё {n} {noun}: {', '.join(empty_slot_labels)}")
    if last_file_age_s is not None and last_file_age_s < _BATCH_HEURISTIC_S:
        mins = max(1, last_file_age_s // 60)
        parts.append(f"последний файл {mins} мин назад — похоже, идёт пачка")

    if not parts:
        return ""
    return "ОЖИДАЕТСЯ: " + " · ".join(parts)


def expected_line_for_snapshot(snap: LabSnapshot, *, now: datetime) -> str:
    """Extract the composer's inputs from a send snapshot: the RU labels of the
    still-empty panel slots and the age of the freshest filled slot."""
    labels = {item.id: item.label_ru for item in panel_items(snap.program)}
    empty = tuple(
        labels[slot.panel_item]
        for slot in snap.slots
        if not slot.filled and slot.panel_item in labels
    )
    filled_at = [
        slot.filled_at for slot in snap.slots if slot.filled and slot.filled_at
    ]
    age = int((now - max(filled_at)).total_seconds()) if filled_at else None
    return build_expected_line(empty_slot_labels=empty, last_file_age_s=age)
