"""The ACTION_EXTENDED payload — one home for the shape every reschedule writes.

Five services extend an action (analyses, treatment ×2, other, waiting period)
and each wrote the same five keys by hand. F2-33 then added `important` to all
five, and the copies were only ever one edit away from disagreeing about when a
reason is worth showing — the exact drift the DRY gate flagged.

The per-action date key differs (`new_end_date` / `new_expected_date` /
`new_scheduled_date`), so it rides `extra` together with any per-service fields.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Mapping


def extend_action_payload(
    *,
    previous_event_id: int,
    full_ru: str,
    full_uz: str,
    extra: Mapping[str, Any],
) -> dict[str, Any]:
    """Build the `ACTION_EXTENDED` payload.

    F2-33: the manager's words are ALWAYS stored; `important` alone decides
    whether the card shows them. Code can only judge «he typed something» —
    fix-6 gives the brain the say, and the reader's legacy fallback keeps old
    events (which carry no flag) rendering exactly as before.
    """
    return {
        "previous_event_id": previous_event_id,
        "full_ru": full_ru,
        "full_uz": full_uz,
        "important": bool(full_ru.strip()),
        **extra,
    }
