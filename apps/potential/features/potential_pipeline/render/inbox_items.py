"""Inbox item renderer (f7 §4.9-2/3) — ONE renderer, two sections: the doctor
items (`section="doctor"`) and the LAB retrofit (`section="analyses"`).

An item = one unread `group_key` cluster (one raise = one item, decided at
raise time by the observer). The item text shows the sender's name and, when
the message ANSWERS a manager question, the quoted question above it.

`InboxItem.text` is Telegram HTML — both consumers render it (the item message
and the dialog's seed question), and the bot's global parse_mode is HTML.
"""

from __future__ import annotations

import html
from dataclasses import dataclass
from typing import TYPE_CHECKING

from apps.potential.models.enums import EventType
from apps.potential.services.track_state.fold import unread_partner_message_events
from libs.telegram.markdown_html import md_to_telegram_html

if TYPE_CHECKING:
    from apps.potential.models.candidate_event import CandidateEvent

_TEXT_KEYS = ("text_ru", "text_uz")


@dataclass(frozen=True, slots=True)
class InboxItem:
    """One unread partner-message cluster, ready to render."""

    group_key: int
    section: str
    text: str
    event_ids: tuple[int, ...]


def _text_of(payload: dict[str, object]) -> str:
    for key in _TEXT_KEYS:
        val = str(payload.get(key) or "")
        if val:
            return val
    return ""


def _quoted_question(
    events: list[CandidateEvent], answers_topic_message_id: object
) -> str | None:
    """The manager question this item answers (paired by topic_message_id)."""
    if answers_topic_message_id is None:
        return None
    for ev in events:
        if (
            ev.event_type is EventType.DOCTOR_MESSAGE
            and ev.payload.get("direction") == "manager"
            and ev.payload.get("topic_message_id") == answers_topic_message_id
        ):
            return _text_of(ev.payload)
    return None


def build_inbox_items(
    events: list[CandidateEvent], *, section: str
) -> list[InboxItem]:
    """The unread items of one section, oldest first, one per group_key."""
    event_type = (
        EventType.DOCTOR_MESSAGE if section == "doctor" else EventType.LAB_MESSAGE
    )
    direction = "doctor" if section == "doctor" else "lab"
    unread = unread_partner_message_events(
        events, event_type=event_type, direction=direction, section=section
    )
    clusters: dict[int, list[CandidateEvent]] = {}
    for ev in unread:
        raw_gk = ev.payload.get("group_key")
        gk = int(raw_gk) if raw_gk is not None else ev.id
        clusters.setdefault(gk, []).append(ev)
    items: list[InboxItem] = []
    for gk, rows in clusters.items():
        first = rows[0]
        # fix-2 ledger 10, site B: the item is sent under the bot's global HTML
        # parse mode, so BOTH halves cross the display boundary here — a `<` in
        # a partner's words used to raise «can't parse entities» and the item
        # never posted at all.
        name = str(first.payload.get("sender_name") or "").strip()
        body = md_to_telegram_html(_text_of(first.payload), quote=False)
        safe_name = html.escape(name, quote=False)
        text = f"<b>{safe_name}</b>:\n{body}" if name else body
        quote = _quoted_question(
            events, first.payload.get("answers_topic_message_id")
        )
        if quote:
            text = f"« {md_to_telegram_html(quote, quote=False)} »\n{text}"
        items.append(
            InboxItem(
                group_key=gk,
                section=section,
                text=text,
                event_ids=tuple(ev.id for ev in rows),
            )
        )
    return sorted(items, key=lambda i: min(i.event_ids))
