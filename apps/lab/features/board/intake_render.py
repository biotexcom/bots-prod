"""Intake rendering (design §3, fix-2 §4.11B): the per-file reply ladder and the
ONE unified checklist card (board + pinned topic share `card_caption`).

Hard-UZ: every entrypoint relies on the caller having set `force_uz()` (the lab
group renders Uzbek for everyone). The DB snapshot is the source of truth. There
is NO in-group animation (owner #10.2a) — the reply ladder carries all in-flight
signal; the card edits only on events (a ✅ lighting up, status change).
"""

from __future__ import annotations

import html as _html
from datetime import date
from typing import TYPE_CHECKING, Literal

from apps.lab.features.board.card_dates import NO_CARD_DATES, CardDates
from apps.lab.features.board.panels import panel_items
from apps.lab.features.board.render import (
    base_caption,
    force_uz,
    program_emoji,
    short_name,
)
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import FileVerdict, LabSendStatus
from libs.core.date_format import format_day_month
from libs.core.timezone import TASHKENT
from libs.telegram.board_card import bold_card_header, compose_card_body
from libs.telegram.markdown_html import md_to_telegram_html

if TYPE_CHECKING:
    from apps.lab.models.send import LabSend
    from apps.lab.models.snapshot import LabSnapshot

# Caption limit is 1024 UTF-16 code units after entity parsing (design §4.11C);
# 50 units of headroom against a long note / future panel growth. Measured
# worst case (SURROGATE_DONOR, all ✅, realistic note) = 831.
CAPTION_BUDGET = 1024 - 50


def file_reply(
    verdict: FileVerdict,
    seen_description: str,
    duplicate_of_name: str | None = None,
) -> str:
    """Per-file reply = the code-set status line + the operator's UZ 'what I
    saw'. For REJECTED_DUPLICATE_FOREIGN the caller passes the OTHER girl's
    name (from the TRAIL fields, so the poller repaint renders it too). F2-50:
    sent as HTML (the status line carries its own `<b>`) — every free field
    (`duplicate_of_name`, `seen_description`) is escaped at this boundary."""
    status = BoardTemplates.status_line(verdict)
    # The VERDICT decides whether a name belongs on the line — never the mere
    # truthiness of `duplicate_of_name`. Two sources of truth for one fact let a
    # stray trail field print a girl's name under an unrelated verdict.
    if verdict is FileVerdict.REJECTED_DUPLICATE_FOREIGN and duplicate_of_name:
        status = f"{status}: {_html.escape(duplicate_of_name)}"
    if not seen_description:
        return status
    return f"{status}\n{_html.escape(seen_description)}"


def _counts(snapshot: LabSnapshot) -> tuple[int, int]:
    filled = sum(1 for slot in snapshot.slots if slot.filled)
    return filled, len(snapshot.slots)


def header_state(snapshot: LabSnapshot) -> str:
    """The aggregate header's state line (no program emoji), from the snapshot."""
    filled, total = _counts(snapshot)
    if snapshot.collected:
        return BoardTemplates.collected_header(total)
    if filled == 0:
        return BoardTemplates.checking_header(filled, total)
    return BoardTemplates.collecting_header(filled, total)


def header_caption(send: LabSend, snapshot: LabSnapshot) -> str:
    """The `🤰 · <state> N/M` line shared by the board card and the topic header."""
    return BoardTemplates.card_line(program_emoji(send.program), header_state(snapshot))


def _utf16_len(s: str) -> int:
    """Caption length as Telegram counts it — UTF-16 code units (emoji = 2)."""
    return len(s.encode("utf-16-le")) // 2


def _slot_displays(snapshot: LabSnapshot) -> dict[str, str]:
    return {item.id: item.display for item in panel_items(snapshot.program)}


def panel_marks(snapshot: LabSnapshot) -> str:
    """The checklist block: ✅/⬜ + display per slot, in panel-item order."""
    displays = _slot_displays(snapshot)
    lines = []
    for slot in snapshot.slots:
        mark = "✅" if slot.filled else "⬜"
        lines.append(f"{mark} {displays.get(slot.panel_item, slot.panel_item)}")
    return "\n".join(lines)


def _status_line(send: LabSend, snapshot: LabSnapshot) -> str:
    # ARRIVED-with-trail shows the live N/M header; every other state (incl.
    # ARRIVED-no-file-yet) keeps today's base wording (clarify C4).
    if send.status is LabSendStatus.ARRIVED and snapshot.trail:
        return header_caption(send, snapshot)
    return base_caption(send)


def _defining_day(
    send: LabSend, snapshot: LabSnapshot, dates: CardDates, *, fallback: date
) -> date:
    """fix-3 §4.10 (item j): the date of the fact this card currently asserts.

    | waiting / announced | the planned visit day     |
    | ARRIVED             | the day she CAME          |
    | COLLECTED           | the day collection ENDED  |
    | NO_SHOW             | the MISSED visit day      |
    | CANCELLED           | the day it was cancelled  |

    Each arm falls through to the next-best known day rather than blanking the
    header: a card with no date is worse than a card with an older one.
    """
    if snapshot.collected and snapshot.collected_at is not None:
        return snapshot.collected_at.astimezone(TASHKENT).date()
    if send.status is LabSendStatus.CANCELLED:
        return dates.closed_at or send.appointment_date or fallback
    if send.status is LabSendStatus.NO_SHOW:
        # The press day is bookkeeping — she failed to come on the day she was
        # DUE, and an evening press must not move that fact to the next day.
        return send.appointment_date or dates.closed_at or fallback
    if send.status is LabSendStatus.ARRIVED:
        return dates.came_on or send.appointment_date or fallback
    return send.appointment_date or fallback


def _header_name_and_date(
    send: LabSend, snapshot: LabSnapshot, *, dates: CardDates
) -> tuple[str, str]:
    """Her short name (or, nameless, the send day) plus the §4.10 date."""
    # timezone.md #1: the created_at fallback is a manager-facing day —
    # convert the UTC timestamptz to the Tashkent business day first.
    created_day = send.created_at.astimezone(TASHKENT).date()
    name = (
        short_name(snapshot.passport_name)
        if snapshot.passport_name
        else format_day_month(created_day)
    )
    day = _defining_day(send, snapshot, dates, fallback=created_day)
    return name, format_day_month(day)


def _block(
    snapshot: LabSnapshot, *, kind: Literal["analysis", "ultrasound"], is_document: bool
) -> str | None:
    displays = _slot_displays(snapshot)
    items = {i.id: i for i in panel_items(snapshot.program)}
    lines = [
        f"{'✅' if slot.filled else '⬜'} "
        f"{displays.get(slot.panel_item, slot.panel_item)}"
        for slot in snapshot.slots
        if items.get(slot.panel_item)
        and items[slot.panel_item].kind == kind
        and items[slot.panel_item].is_document == is_document
    ]
    return "\n".join(lines) if lines else None


def checklist_blocks(snapshot: LabSnapshot) -> tuple[str, ...]:
    """F2-60: analyses / УЗИ (incl. video, F2-56) / anketa, blank-line
    separated, each block omitted when empty (a program with no anketa slot
    renders 2 blocks, never a stray blank)."""
    candidates = (
        _block(snapshot, kind="analysis", is_document=False),
        _block(snapshot, kind="ultrasound", is_document=False),
        _block(snapshot, kind="analysis", is_document=True),
    )
    return tuple(b for b in candidates if b is not None)


def card_caption(
    send: LabSend,
    snapshot: LabSnapshot,
    *,
    expanded: bool,
    manager: str | None,
    dates: CardDates = NO_CARD_DATES,
) -> str:
    """The ONE checklist-card caption — board and pinned topic share this render.

    Rendered as Telegram HTML (item 14, F2-60): a bold `{name} {date}` header
    is the ONE line every card carries; the status/verdict line (+ manager +
    note) follows on its own blank-line-separated block; expanded appends the
    3 checklist blocks (analyses / УЗИ / anketa), each blank-line separated.
    Every embedded free field (pseudonym, note) is escaped via
    `md_to_telegram_html` so a literal `<`/`&` is never an injection/parse risk.
    If a long note ever pushes the caption over budget, degrade deterministically
    to the header + «✅ Yig'ildi N» + the missing-⬜ lines only (design §4.11C) —
    never a silent edit failure. `manager=None` (tests/legacy callers) → no
    manager line. `dates` (fix-3 §4.10) carries the two days that are not on the
    send row — callers resolve them once via `card_dates_for`; an arm that does
    not apply to this status is simply ignored.
    """
    force_uz()
    name, date_str = _header_name_and_date(send, snapshot, dates=dates)
    header = bold_card_header(name, date_str)
    status_parts = [_status_line(send, snapshot)]
    if manager:
        status_parts.append(md_to_telegram_html(f"**{manager}**"))
    status = "\n".join(status_parts)
    blocks = checklist_blocks(snapshot) if expanded else ()
    full = compose_card_body(header=header, status=status, blocks=blocks)
    if _utf16_len(full) <= CAPTION_BUDGET:
        return full
    filled = sum(1 for slot in snapshot.slots if slot.filled)
    missing = "\n".join(
        f"⬜ {_slot_displays(snapshot).get(slot.panel_item, slot.panel_item)}"
        for slot in snapshot.slots
        if not slot.filled
    )
    degraded = BoardTemplates.collected_short(filled)
    if missing:
        return f"{header}\n\n{degraded}\n{missing}"
    return f"{header}\n\n{degraded}"
