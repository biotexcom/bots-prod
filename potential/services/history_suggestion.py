"""History-last suggestion builder for the [↩️ В обзвон] callback flow.

Phase S6 Phase 9 — finds the most recent cancellation/rejection event whose
`reason_code` belongs to the eligible callback set, packages it as a
`Suggestion` for `PreconfirmTextInputFlow` step 0.

Pure function. No I/O. Synchronous. Logs only at the call site, not here.

`doctor_reject` is intentionally excluded (archive-only path per
`docs/potential/callback-flow.md` §"Критерии — подсказка причины из истории").
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any, Final

from libs.flows.preconfirm import Suggestion
from libs.i18n import _lang_var
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType

# Reason codes eligible to surface as a callback suggestion. Stored in the
# event payload (since S4) — must match the persisted ReasonCode values.
# `doctor_reject` is excluded: archive-only.
_CALLBACK_REASON_CODES: Final[frozenset[str]] = frozenset(
    {
        "no_show",
        "not_treated",
        "stopped_coke",
        "period_cancelled",
        "other_cancelled",
        "not_joined",
    }
)

_ELIGIBLE_EVENT_TYPES: Final[frozenset[EventType]] = frozenset(
    {
        EventType.ACTION_CANCELLED,
        EventType.CONTACT_NOT_JOINED_PROGRAM,
    }
)

_HISTORY_SUGGESTION_CODE: Final[str] = "history_last"


def build_history_suggestion(
    events: Iterable[CandidateEvent],
) -> Suggestion | None:
    """Pick the newest eligible cancellation event and wrap as a Suggestion.

    `events` is expected sorted ascending by `(created_at, id)` — the
    repository contract (`get_for_contact`). We iterate in reverse and return
    on the first match, so the suggestion always reflects the LATEST eligible
    event.

    Returns `None` when no eligible event exists. Callers should then route
    the trainee directly to the manual-input branch of the preconfirm flow.

    Performance: `reversed()` over a list is O(1) per step (no full reversal
    allocation, unlike `events[::-1]`). We materialize once via `list(...)`
    because `reversed()` requires `__reversed__` which generators lack.
    """
    events_list = list(events)
    for ev in reversed(events_list):
        if ev.event_type not in _ELIGIBLE_EVENT_TYPES:
            continue
        payload = ev.payload
        reason_code = payload.get("reason_code")
        if not isinstance(reason_code, str):
            continue
        if reason_code not in _CALLBACK_REASON_CODES:
            continue
        return _suggestion_from_payload(payload)
    return None


def _suggestion_from_payload(payload: dict[str, Any]) -> Suggestion:
    """Build a Suggestion from one event payload.

    Honors the legacy `reason` + `lang` shape used by older events (pre-S4
    migrations) — falls back to a single-language string mirrored across both
    branches when only `reason` is present, so the trainee still sees
    something meaningful even on ancient rows.
    """
    reason_ru = _coalesce_str(payload.get("reason_ru"), payload.get("reason"))
    reason_uz = _coalesce_str(payload.get("reason_uz"), payload.get("reason"))
    # Display label: prefer the trainee's current language when picking which
    # text to surface on the chooser button. The button stays single-line.
    lang = _lang_var.get()
    label_text = reason_uz if lang == "uz" else reason_ru
    return Suggestion(
        code=_HISTORY_SUGGESTION_CODE,
        label=label_text,
        reason_ru=reason_ru,
        reason_uz=reason_uz,
    )


def _coalesce_str(*values: object) -> str:
    """Return the first non-empty string from `values`; empty string if none."""
    for v in values:
        if isinstance(v, str) and v:
            return v
    return ""
