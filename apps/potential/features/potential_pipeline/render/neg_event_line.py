"""Render a negative event as a track line for preconfirm/confirmation (S26)."""

from __future__ import annotations

import html as _html
from typing import Final

from apps.potential.common.constants import COKE_COURSE_DAYS
from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.weekday import (
    format_day_month_short,
)
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.models.track_state import CokeState

_STATUS_RED: Final[str] = "🔴"
_STATUS_CROSS: Final[str] = "❌"

_ICON_MAP: Final[dict[str, str]] = {
    "period_cancelled": ActionIcon.PERIOD.value,
    "stopped_coke": ActionIcon.COKE.value,
    "no_show": ActionIcon.ANALYSES.value,
    "not_treated": ActionIcon.TREATMENT.value,
    "other_cancelled": ActionIcon.OTHER.value,
}

_EVENT_TYPE_ICON: Final[dict[str, str]] = {
    EventType.DIF_SKIPPED: ActionIcon.DIF.value,
    EventType.NOT_FLOWN: ActionIcon.FLIGHT.value,
}


def render_neg_event_line(
    ev: CandidateEvent,
    *,
    lang: str = "ru",
    coke: CokeState | None = None,
) -> str:
    status = _resolve_status(ev)
    icon = _resolve_icon(ev)
    date_str = format_day_month_short(ev.created_at.date())

    header = f"{status} {icon} {date_str}"
    if coke is not None and ev.payload.get("reason_code") == "stopped_coke":
        total = COKE_COURSE_DAYS * (1 + coke.extension_count)
        header = f"{header} {coke.coke_total_days}/{total}"

    full_text = _resolve_full_text(ev, lang=lang)
    if full_text:
        escaped = _html.escape(full_text)
        return f"{header}\n<blockquote expandable>{escaped}</blockquote>"
    return header


def _resolve_status(ev: CandidateEvent) -> str:
    if ev.event_type == EventType.CONTACT_REJECTED:
        return _STATUS_RED
    if ev.event_type in (EventType.ANALYSIS_RESULT, EventType.ANALYSIS_DONOR_RESULT):
        return _STATUS_RED
    return _STATUS_CROSS


def _resolve_icon(ev: CandidateEvent) -> str:
    if ev.event_type in _EVENT_TYPE_ICON:
        return _EVENT_TYPE_ICON[ev.event_type]
    if ev.event_type == EventType.CONTACT_REJECTED:
        return ActionIcon.DOCTOR_1ST.value
    if ev.event_type in (EventType.ANALYSIS_RESULT, EventType.ANALYSIS_DONOR_RESULT):
        return ActionIcon.ANALYSES.value
    reason_code = ev.payload.get("reason_code", "")
    return _ICON_MAP.get(reason_code, "❓")


def _resolve_full_text(ev: CandidateEvent, *, lang: str) -> str:
    p = ev.payload
    if lang == "uz":
        return str(p.get("full_uz", "")) or str(p.get("full_ru", ""))
    return str(p.get("full_ru", "")) or str(p.get("full_uz", ""))
