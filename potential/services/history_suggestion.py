"""History suggestion builders for preconfirm flows.

`build_history_suggestion` — callback flow (S6 Phase 9): finds the most recent
cancellation/rejection event whose `reason_code` belongs to the eligible
callback set.

`build_negative_event_suggestion` — archive + callback preconfirm (S17a §4):
finds the LATEST negative event from 5 types for the [📋 Готовая] button.

Pure functions. No I/O. Synchronous. Logs only at the call site, not here.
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


# --- S17a §4: negative-event suggestion for [📋 Готовая] button -----------

_NEGATIVE_EVENT_TYPES_WITH_VERDICT: Final[frozenset[EventType]] = frozenset(
    {
        EventType.ANALYSIS_RESULT,
        EventType.ANALYSIS_DONOR_RESULT,
    }
)

_NEGATIVE_EVENT_TYPES_UNCONDITIONAL: Final[frozenset[EventType]] = frozenset(
    {
        EventType.DIF_SKIPPED,
        EventType.NOT_FLOWN,
    }
)

_NEGATIVE_CANCELLED_REASON_CODES: Final[frozenset[str]] = frozenset(
    {
        "not_treated",
        "stopped_coke",
        "period_cancelled",
        "no_show",
        "other_cancelled",
    }
)

_NEGATIVE_SUGGESTION_CODE: Final[str] = "negative_event"


def _is_negative_event(ev: CandidateEvent) -> bool:
    if ev.event_type in _NEGATIVE_EVENT_TYPES_UNCONDITIONAL:
        return True
    if ev.event_type in _NEGATIVE_EVENT_TYPES_WITH_VERDICT:
        return ev.payload.get("verdict") == "rejected"
    if ev.event_type == EventType.ACTION_CANCELLED:
        return ev.payload.get("reason_code") in _NEGATIVE_CANCELLED_REASON_CODES
    return ev.event_type == EventType.CONTACT_REJECTED


def build_negative_event_suggestion(
    events: Iterable[CandidateEvent],
) -> Suggestion | None:
    """Find the LATEST negative event and wrap as a Suggestion.

    Delegates to find_last_negative_event for priority logic.
    """
    ev = find_last_negative_event(events)
    if ev is None:
        return None
    return _negative_suggestion_from_payload(ev.payload)


def _negative_suggestion_from_payload(payload: dict[str, Any]) -> Suggestion:
    short_ru = _coalesce_str(payload.get("short_ru")) or _coalesce_str(
        payload.get("full_ru"),
    )
    short_uz = _coalesce_str(payload.get("short_uz")) or _coalesce_str(
        payload.get("full_uz"),
    )
    lang = _lang_var.get()
    label_text = short_uz if lang == "uz" else short_ru
    return Suggestion(
        code=_NEGATIVE_SUGGESTION_CODE,
        label=label_text,
        reason_ru=short_ru,
        reason_uz=short_uz,
    )


def find_last_negative_event(
    events: Iterable[CandidateEvent],
) -> CandidateEvent | None:
    """Find the LATEST negative event, with CONTACT_REJECTED priority.

    CONTACT_REJECTED always wins over ACTION_CANCELLED because it's the
    root cause — cancellations are consequences of the rejection.
    """
    events_list = list(events)
    rejection: CandidateEvent | None = None
    last_neg: CandidateEvent | None = None
    for ev in reversed(events_list):
        if not _is_negative_event(ev):
            continue
        if last_neg is None:
            last_neg = ev
        if ev.event_type == EventType.CONTACT_REJECTED:
            rejection = ev
            break
    return rejection or last_neg
