"""Intake rendering (design §3): the per-file reply, the aggregate N/M header,
and a best-effort walking-dots animator for the actively-collecting topic.

Hard-UZ: every entrypoint relies on the caller having set `force_uz()` (the lab
group renders Uzbek for everyone). The DB snapshot is the source of truth — the
animator is purely cosmetic, never raises into the orchestration, and is normally
ended by an explicit `stop()`.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import structlog
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramNotFound,
)

from apps.lab.features.board.panels import panel_items
from apps.lab.features.board.render import base_caption, force_uz, program_emoji
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import FileVerdict, LabSendStatus
from libs.templates.waiting_phrases import with_dots

if TYPE_CHECKING:
    from apps.lab.models.send import LabSend
    from apps.lab.models.snapshot import LabSnapshot
    from libs.telegram.group_sender import GroupSender

# Caption limit is 1024 UTF-16 code units after entity parsing (design §4.11C);
# 50 units of headroom against a long note / future panel growth. Measured
# worst case (SURROGATE_DONOR, all ✅, realistic note) = 831.
CAPTION_BUDGET = 1024 - 50

logger = structlog.get_logger(__name__)

# The animator rides the paced GroupSender: TelegramRetryAfter is absorbed by the
# sender (never reaches here), so only BadRequest/NotFound are the transient
# continue-catch. Its ticks coalesce per message id (fix-2 deletes the animator).
_TG_EDIT_ERRORS = (TelegramBadRequest, TelegramNotFound)
_ANIM_INTERVAL = 1.5


def file_reply(verdict: FileVerdict, seen_description: str) -> str:
    """Per-file reply = the code-set status line + the operator's UZ 'what I saw'."""
    status = BoardTemplates.status_line(verdict)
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


def card_caption(send: LabSend, snapshot: LabSnapshot, *, expanded: bool) -> str:
    """The ONE checklist-card caption — board and pinned topic share this render.

    Collapsed = status line (+ note). Expanded appends the ✅/⬜ panel. If a long
    note ever pushes the caption over budget, degrade deterministically to
    «✅ Yig'ildi N» + the missing-⬜ lines only (design §4.11C) — never a silent
    edit failure.
    """
    force_uz()
    parts = [_status_line(send, snapshot)]
    if send.note_uz:
        parts.append(f"\U0001f4dd {send.note_uz}")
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


class HeaderAnimator:
    """ONE walking-dots task per actively-collecting topic (design §3). Process-
    local — a post-restart cache miss is acceptable (the snapshot is the truth, a
    static header self-heals on the next counter change). Best-effort: transient
    edit errors are swallowed and the loop keeps retrying until `stop()`; an
    unexpected API error logs a warning and ends the task. NEVER raises into the
    orchestration."""

    __slots__ = ("_sender", "_tasks")

    def __init__(self, sender: GroupSender) -> None:
        self._sender = sender
        self._tasks: dict[int, asyncio.Task[None]] = {}

    def start(
        self,
        send_id: int,
        *,
        group_id: int,
        message_id: int,
        base_text: str,
    ) -> None:
        self.stop(send_id)
        task = asyncio.create_task(
            self._loop(group_id, message_id, base_text),
            name=f"lab-hdr-anim-{send_id}",
        )
        self._tasks[send_id] = task
        task.add_done_callback(lambda _t: self._tasks.pop(send_id, None))

    def stop(self, send_id: int) -> None:
        task = self._tasks.pop(send_id, None)
        if task is not None and not task.done():
            task.cancel()

    async def _loop(self, group_id: int, message_id: int, base_text: str) -> None:
        tick = 0
        while True:
            await asyncio.sleep(_ANIM_INTERVAL)
            tick += 1
            try:
                await self._sender.edit_message_text(
                    group_id,
                    message_id,
                    with_dots(base_text, tick),
                    parse_mode=None,
                )
            except _TG_EDIT_ERRORS:
                continue
            except TelegramAPIError as exc:
                logger.warning("lab_header_anim_failed", error=str(exc))
                return
