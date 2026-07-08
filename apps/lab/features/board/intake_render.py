"""Intake rendering (design §3, fix-2 §4.11B): the per-file reply ladder and the
ONE unified checklist card (board + pinned topic share `card_caption`).

Hard-UZ: every entrypoint relies on the caller having set `force_uz()` (the lab
group renders Uzbek for everyone). The DB snapshot is the source of truth. There
is NO in-group animation (owner #10.2a) — the reply ladder carries all in-flight
signal; the card edits only on events (a ✅ lighting up, status change).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from apps.lab.features.board.panels import panel_items
from apps.lab.features.board.render import base_caption, force_uz, program_emoji
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import FileVerdict, LabSendStatus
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
    name (from the TRAIL fields, so the poller repaint renders it too)."""
    status = BoardTemplates.status_line(verdict)
    # The VERDICT decides whether a name belongs on the line — never the mere
    # truthiness of `duplicate_of_name`. Two sources of truth for one fact let a
    # stray trail field print a girl's name under an unrelated verdict.
    if verdict is FileVerdict.REJECTED_DUPLICATE_FOREIGN and duplicate_of_name:
        status = f"{status}: {duplicate_of_name}"
    if not seen_description:
        return status
    return f"{status}\n{seen_description}"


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


def card_caption(
    send: LabSend,
    snapshot: LabSnapshot,
    *,
    expanded: bool,
    manager: str | None,
) -> str:
    """The ONE checklist-card caption — board and pinned topic share this render.

    Rendered as Telegram HTML (item 14): the manager `pseudonym` shows as a bold
    first line and every embedded free field (pseudonym, note) is escaped via
    `md_to_telegram_html` so a literal `<`/`&` is never an injection/parse risk.
    Collapsed = manager + status line (+ note). Expanded appends the ✅/⬜ panel.
    If a long note ever pushes the caption over budget, degrade deterministically
    to «✅ Yig'ildi N» + the missing-⬜ lines only (design §4.11C) — never a silent
    edit failure. `manager=None` (tests/legacy callers) → no manager line.
    """
    force_uz()
    parts: list[str] = []
    if manager:
        parts.append(md_to_telegram_html(f"**{manager}**"))
    parts.append(_status_line(send, snapshot))
    if send.note_uz:
        parts.append(f"\U0001f4dd {md_to_telegram_html(send.note_uz)}")
    body = "\n".join(parts)
    full = f"{body}\n\n{panel_marks(snapshot)}" if expanded else body
    if _utf16_len(full) <= CAPTION_BUDGET:
        return full
    filled = sum(1 for slot in snapshot.slots if slot.filled)
    displays = _slot_displays(snapshot)
    missing = "\n".join(
        f"⬜ {displays.get(slot.panel_item, slot.panel_item)}"
        for slot in snapshot.slots
        if not slot.filled
    )
    degraded = BoardTemplates.collected_short(filled)
    return f"{degraded}\n{missing}" if missing else degraded
