"""Intake rendering (design §3, fix-2 §4.11B): the per-file reply ladder and the
ONE unified checklist card (board + pinned topic share `build_rich_card`).

The caller owns the language: every entrypoint relies on `force_lang()` (the lab
group renders Uzbek for everyone). The DB snapshot is the source of truth. There
is NO in-group animation (owner #10.2a) — the reply ladder carries all in-flight
signal; the card edits only on events (a ✅ lighting up, status change).
"""

from __future__ import annotations

import html as _html
from datetime import date
from typing import TYPE_CHECKING

from apps.lab.features.board.card_dates import NO_CARD_DATES, CardDates
from apps.lab.features.board.panels import panel_items
from apps.lab.features.board.render import (
    program_emoji,
    short_name,
)
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import FileVerdict, LabSendStatus
from libs.core.date_format import format_day_month
from libs.core.timezone import TASHKENT

if TYPE_CHECKING:
    from apps.lab.models.send import LabSend
    from apps.lab.models.snapshot import LabSnapshot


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


def _slot_displays(snapshot: LabSnapshot) -> dict[str, str]:
    return {item.id: item.display for item in panel_items(snapshot.program)}


_BAR_CELLS = 8


def progress_bar(filled: int, total: int) -> str:
    """The collection's shape in 8 cells (fix-3 §4.17): 🟩 filled, ⬜ pending.

    Scaled, not exact — 34 slots do not fit 8 cells, so the counter beneath
    carries the number. One filled slot always lights ONE cell: the design's
    «empty until the first result» means an empty bar is a statement, and a
    result that rounds to zero must not go on making it.
    """
    if total <= 0:
        return ""  # a program with no panel must not divide
    green = 0 if filled <= 0 else max(1, round(filled / total * _BAR_CELLS))
    green = min(green, _BAR_CELLS)
    return "🟩" * green + "⬜" * (_BAR_CELLS - green)


def _state_zone(send: LabSend, snapshot: LabSnapshot, *, day: date) -> list[str]:
    """Zone 2 (fix-3 §4.17): what this card asserts right now, dated.

    Reached through `card_state_zone`, which splits it into the pieces the rich
    card draws separately.

    Terminal states are ONE line and no bar — the collection is over, and a bar
    frozen at 3/34 would only invite the question «is it still filling?».
    """
    day_str = format_day_month(day)
    if send.status is LabSendStatus.NO_SHOW:
        return [BoardTemplates.no_show_line(day_str)]
    if send.status is LabSendStatus.CANCELLED:
        return [BoardTemplates.cancelled_line(day_str)]
    if send.status is not LabSendStatus.ARRIVED:
        return [BoardTemplates.waiting_line(day_str)]
    filled, total = _counts(snapshot)
    bar = progress_bar(filled, total)
    tail = (
        BoardTemplates.collected_line(day_str)
        if snapshot.collected
        else BoardTemplates.came_line(day_str)
    )
    counter = f"{bar}  {BoardTemplates.bar_counter(filled, total)}" if bar else ""
    return [line for line in (counter, tail) if line]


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


def _header_name(send: LabSend, snapshot: LabSnapshot, *, created_day: date) -> str:
    """Zone 1 (fix-3 §4.17): her program and her short name — nothing else.
    Nameless (the passport has not been read yet) she is known by her send
    day, which is what the operator has to go on."""
    name = (
        short_name(snapshot.passport_name)
        if snapshot.passport_name
        else format_day_month(created_day)
    )
    return f"{program_emoji(send.program)} {name}"


# --- the three zone seams the RICH card renders from (queue №10) ---
# This module owns WHAT each zone says; `rich_card.py` owns how it is drawn.
# Until queue №10 an HTML `card_caption` drew the same zones here and the two
# had to be kept in step — that render is gone, and these three are what is
# left of it.


def header_line(
    send: LabSend, snapshot: LabSnapshot, *, dates: CardDates = NO_CARD_DATES
) -> str:
    """Zone 1 as PLAIN text — her program glyph and short name, nothing else.

    The HTML caption wraps the same string in `<b>`; the rich card makes it a
    paragraph. `dates` is accepted for signature symmetry with the other seams
    and is not read: the header carries no date (fix-3 §4.17 moved it into the
    state line)."""
    _ = dates
    created_day = send.created_at.astimezone(TASHKENT).date()
    return _header_name(send, snapshot, created_day=created_day)


def card_state_zone(
    send: LabSend, snapshot: LabSnapshot, *, dates: CardDates = NO_CARD_DATES
) -> tuple[str, str, str]:
    """Zone 2, split into its three renderable pieces: (bar, counter, state).

    The HTML caption glues bar+counter into one line and joins them with the
    state; the rich card needs the COUNTER separately because it is a bold NODE
    there (never `code` — owner, probe 4506). An empty bar means a terminal
    state: one line, no bar, exactly as `_state_zone` decides."""
    day = _defining_day(
        send, snapshot, dates, fallback=send.created_at.astimezone(TASHKENT).date()
    )
    if send.status is not LabSendStatus.ARRIVED:
        return "", "", _state_zone(send, snapshot, day=day)[0]
    filled, total = _counts(snapshot)
    bar = progress_bar(filled, total)
    tail = (
        BoardTemplates.collected_line(format_day_month(day))
        if snapshot.collected
        else BoardTemplates.came_line(format_day_month(day))
    )
    return bar, BoardTemplates.bar_counter(filled, total), tail


def checklist_groups(
    snapshot: LabSnapshot,
) -> tuple[tuple[str, tuple[tuple[str, bool], ...]], ...]:
    """The three groups as (title, rows) — the rich card's own shape.

    Same partition and same omit-when-empty rule as `checklist_blocks`, but the
    rows carry the FILLED flag instead of a typed ✅/⬜ glyph, because the rich
    card draws a native checkbox from it."""
    displays = _slot_displays(snapshot)
    items = {i.id: i for i in panel_items(snapshot.program)}
    specs = (
        (BoardTemplates.group_analyses(), "analysis", False),
        (BoardTemplates.group_ultrasound(), "ultrasound", False),
        (BoardTemplates.group_anketa(), "analysis", True),
    )
    out: list[tuple[str, tuple[tuple[str, bool], ...]]] = []
    for title, kind, is_document in specs:
        rows = tuple(
            (displays.get(slot.panel_item, slot.panel_item), slot.filled)
            for slot in snapshot.slots
            if items.get(slot.panel_item)
            and items[slot.panel_item].kind == kind
            and items[slot.panel_item].is_document == is_document
        )
        if rows:
            out.append((title, rows))
    return tuple(out)
