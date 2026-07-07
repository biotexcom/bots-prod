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

from apps.lab.features.board.render import program_emoji
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import FileVerdict
from libs.templates.waiting_phrases import with_dots

if TYPE_CHECKING:
    from apps.lab.models.send import LabSend
    from apps.lab.models.snapshot import LabSnapshot
    from libs.telegram.group_sender import GroupSender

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
