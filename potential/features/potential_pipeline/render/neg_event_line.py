"""Render a negative event as a track line for preconfirm/confirmation (S26)."""

from __future__ import annotations

from typing import Final

from potential.features.potential_pipeline.render.weekday import format_day_month_short
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType

_STATUS_RED: Final[str] = "🔴"
_STATUS_CROSS: Final[str] = "❌"

_ICON_MAP: Final[dict[str, str]] = {
    "period_cancelled": "🌙",
    "stopped_coke": "💊",
    "no_show": "🧪",
    "not_treated": "🤒",
    "other_cancelled": "🔖",
}

_EVENT_TYPE_ICON: Final[dict[str, str]] = {
    EventType.DIF_SKIPPED: "💉",
    EventType.NOT_FLOWN: "✈️",
}


def render_neg_event_line(ev: CandidateEvent, *, lang: str = "ru") -> str:
    status = _resolve_status(ev)
    icon = _resolve_icon(ev)
    date_str = format_day_month_short(ev.created_at.date())
    detail = _resolve_detail(ev)

    header = f"{status} {icon} {date_str}"
    if detail:
        header = f"{header} {detail}"

    short_text = _resolve_short_text(ev, lang=lang)
    if short_text:
        return f"{header}\n  «{short_text}»"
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
        return "🥼"
    if ev.event_type in (EventType.ANALYSIS_RESULT, EventType.ANALYSIS_DONOR_RESULT):
        return "🧪"
    reason_code = ev.payload.get("reason_code", "")
    return _ICON_MAP.get(reason_code, "❓")


def _resolve_detail(ev: CandidateEvent) -> str:
    p = ev.payload
    if p.get("reason_code") == "stopped_coke":
        day = p.get("coke_day")
        total = p.get("coke_total_days")
        if day is not None and total is not None:
            return f"{day}/{total}"
    return ""


def _resolve_short_text(ev: CandidateEvent, *, lang: str) -> str:
    p = ev.payload
    if lang == "uz":
        return (
            str(p.get("short_uz", ""))
            or str(p.get("short_ru", ""))
            or str(p.get("full_uz", ""))
            or str(p.get("full_ru", ""))
        )
    return (
        str(p.get("short_ru", ""))
        or str(p.get("short_uz", ""))
        or str(p.get("full_ru", ""))
        or str(p.get("full_uz", ""))
    )
