"""The ACTION_EXTENDED payload — one home for the shape every reschedule writes.

Five services extend an action (analyses, treatment ×2, other, waiting period)
and each wrote the same five keys by hand. F2-33 then added `important` to all
five, and the copies were only ever one edit away from disagreeing about when a
reason is worth showing — the exact drift the DRY gate flagged.

The per-action date key differs (`new_end_date` / `new_expected_date` /
`new_scheduled_date`), so it rides `extra` together with any per-service fields.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True, slots=True)
class ManagerReason:
    """The manager's reason for an action, plus the brain's materiality flag.

    One value instead of three parallel arguments — a writer whose signature
    would otherwise cross the argument cap takes this. `important=None` keeps
    `extend_action_payload`'s legacy derivation (fix-6 T5).
    """

    full_ru: str = ""
    full_uz: str = ""
    important: bool | None = None


def extend_action_payload(
    *,
    previous_event_id: int,
    full_ru: str,
    full_uz: str,
    extra: Mapping[str, Any],
    important: bool | None = None,
) -> dict[str, Any]:
    """Build the `ACTION_EXTENDED` payload.

    F2-33: the manager's words are ALWAYS stored; `important` alone decides
    whether the card shows them. Code can only judge «he typed something» —
    fix-6 gives the brain the say via the `important` argument, and `None`
    keeps the legacy derivation so old events (which carry no flag) and
    callers with no brain judgment render exactly as before.
    """
    overlap = {"previous_event_id", "full_ru", "full_uz", "important"} & extra.keys()
    if overlap:
        # `extra` is splatted last — without this, a colliding key would
        # silently override the derived value and defeat the single
        # derivation point this module exists for.
        raise ValueError(f"extra must not override reserved keys: {sorted(overlap)}")
    return {
        "previous_event_id": previous_event_id,
        "full_ru": full_ru,
        "full_uz": full_uz,
        "important": bool(full_ru.strip()) if important is None else important,
        **extra,
    }
