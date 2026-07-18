"""The doctor topic's media seam (f7 §4.13 + f8b §4.9).

Split out of `handlers.py` to keep it lean: three live branches for an inbound
non-text message —
- voice / video_note → a transcript line (supervised fire-and-forget, >500 ms
  rule); a failure degrades to the honest `[voice transcript unavailable]` line;
- captioned photo/document/video → a line carrying its file;
- a BARE file (no caption) → captured + AWAITED-classified, submitted as a
  `[file f{id}] {category}` glance line; a capture failure degrades to an
  id-less `[file] unclassified` line + an error-topic page.
Only content types with NO file (stickers, locations) stay log-and-ignore.
All fire-and-forget work rides `_spawn_media_task` (strong-ref set +
done-callback) so an escaped failure pages the error topic.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import tempfile
from collections.abc import Coroutine
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramNetworkError,
    TelegramServerError,
)

from apps.doctor.features.board.render import force_ru
from libs.core.timezone import now_tashkent
from libs.files.markers import file_marker_line
from libs.flows.topic_turns import TopicKey, TopicLine
from libs.models.enums import FileCategory, FileSource, Surface
from libs.telegram.direct_address import is_direct_address
from libs.vision.transcribe import (
    VOICE_TRANSCRIPT_PREFIX,
    VOICE_TRANSCRIPT_UNAVAILABLE,
)

if TYPE_CHECKING:
    from aiogram import Bot
    from aiogram.fsm.context import FSMContext
    from aiogram.types import Message

    from apps.doctor.services.dialog_service import DoctorDialogService
    from libs.files.capture import FileCaptureService
    from libs.flows.topic_turns import TopicTurnConductor
    from libs.vision.transcribe import AudioTranscriber

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class DoctorMediaSeam:
    """The media handler's four deps, bundled so the seam functions stay
    below the argument cap (one object per turn, resolved by the handler)."""

    dialog: DoctorDialogService
    conductor: TopicTurnConductor
    transcriber: AudioTranscriber
    capture: FileCaptureService


@dataclass(frozen=True, slots=True)
class _MediaJob:
    """One inbound file's identity — shared by the transcribe and capture
    seams so neither needs a long argument list."""

    key: TopicKey
    message_id: int
    from_id: int
    file_id: str
    file_kind: str
    mime: str
    contact_id: int
    ts: str


# Supervised fire-and-forget (>500 ms rule) — strong-ref set + a done-callback
# so an escaped failure pages the error topic.
_MEDIA_TASKS: set[asyncio.Task[None]] = set()


def _spawn_media_task(coro: Coroutine[Any, Any, None]) -> None:
    task = asyncio.create_task(coro)
    _MEDIA_TASKS.add(task)
    task.add_done_callback(_MEDIA_TASKS.discard)
    task.add_done_callback(_log_media_task_failure)


def _log_media_task_failure(task: asyncio.Task[None]) -> None:
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        logger.error("voice_transcribe_task_failed", exc_info=exc)


async def _retire_live_keyboards(msg: Message, state: FSMContext) -> None:
    """A4: new input retires every earlier keyboard the moment it lands —
    pressing a stale ✅ later would confirm a stale intent. 400s suppressed
    (already-stripped / user messages in the ledger)."""
    assert msg.bot is not None
    data = await state.get_data()
    # Transient-complete per error-handling.md §5: a Telegram blip while
    # stripping an OLD keyboard must never abort ingesting the NEW line.
    for mid in data.get("dialog_msg_ids", []):
        with contextlib.suppress(
            TelegramBadRequest, TelegramNetworkError, TelegramServerError
        ):
            await msg.bot.edit_message_reply_markup(
                chat_id=msg.chat.id, message_id=int(mid), reply_markup=None
            )


def _captioned_media_of(msg: Message) -> tuple[str, str] | None:
    """(file_id, kind) of a captioned photo/document/video, else None."""
    if msg.photo:
        return msg.photo[-1].file_id, "photo"
    if msg.document is not None:
        return msg.document.file_id, "document"
    if msg.video is not None:
        return msg.video.file_id, "video"
    return None


def _bare_file_mime(msg: Message, file_kind: str) -> str:
    """The captured bare file's MIME by kind (f8b §4.9)."""
    if file_kind == "photo":
        return "image/jpeg"
    if file_kind == "video":
        return (msg.video.mime_type if msg.video else None) or "video/mp4"
    return (
        msg.document.mime_type if msg.document else None
    ) or "application/octet-stream"


async def _transcribe_and_submit(
    bot: Bot, seam: DoctorMediaSeam, job: _MediaJob
) -> None:
    """Download → transcribe → submit the line. Failure degrades to the honest
    `[voice transcript unavailable]` line + an error-topic page — the humans'
    thread stays observed either way (f7 §4.13)."""
    transcript: str | None = None
    size = 0
    raised = False
    try:
        file = await bot.get_file(job.file_id)
        buf = await bot.download(file)
        data = buf.read() if buf is not None else b""
        size = len(data)
        if data:
            transcript = await seam.transcriber.transcribe(
                data=data,
                mime=job.mime,
                contact_id=job.contact_id,
                surface=Surface.DOCTOR_OPERATOR,
            )
    except Exception:
        raised = True
        logger.exception(
            "voice_transcribe_failed",
            chat_id=job.key.chat_id,
            thread_id=job.key.thread_id,
            contact_id=job.contact_id,
        )
    if transcript:
        text = f"{VOICE_TRANSCRIPT_PREFIX} {transcript}"
        logger.info(
            "voice_transcribed",
            contact_id=job.contact_id,
            size=size,
            chars=len(transcript),
        )
    else:
        text = VOICE_TRANSCRIPT_UNAVAILABLE
        if not raised:  # the except above already paged this failure once
            logger.error(
                "voice_transcribe_failed",
                chat_id=job.key.chat_id,
                thread_id=job.key.thread_id,
                contact_id=job.contact_id,
            )
    await seam.conductor.submit(
        job.key,
        TopicLine(
            message_id=job.message_id,
            from_id=job.from_id,
            text=text,
            surface=Surface.DOCTOR_OPERATOR.value,
            ts=job.ts,
        ),
    )


async def _capture_bare_file(bot: Bot, seam: DoctorMediaSeam, job: _MediaJob) -> None:
    """Download → total-capture + AWAITED classify → submit the glance marker
    line (f8b §4.9). A failure degrades to an id-less `[file] unclassified`
    line + an error-topic page — the thread stays observed either way (the
    voice-degrade precedent)."""
    # mkstemp, not a file_id-derived name: sanitized-truncated ids can collide
    # across concurrent downloads (post-work pre-mortem) — two jobs would then
    # capture each other's bytes.
    fd, scratch_name = tempfile.mkstemp(prefix="doctor_file_", suffix=".bin")
    os.close(fd)
    scratch = Path(scratch_name)
    record_id: int | None = None
    category = FileCategory.UNCLASSIFIED
    try:
        file = await bot.get_file(job.file_id)
        await bot.download(file, destination=str(scratch))
        _ref, record_id, category = await seam.capture.capture_and_classify(
            local_path=scratch,
            file_id=job.file_id,
            source=FileSource.DOCTOR,
            contact_id=job.contact_id,
            created_by=job.from_id,
            mime=job.mime,
        )
        logger.info(
            "doctor_bare_file_captured",
            contact_id=job.contact_id,
            files_row_id=record_id,
            category=category.value,
        )
    except Exception:
        logger.exception(
            "doctor_bare_file_capture_failed",
            chat_id=job.key.chat_id,
            thread_id=job.key.thread_id,
            contact_id=job.contact_id,
        )
    finally:
        with contextlib.suppress(OSError):
            scratch.unlink(missing_ok=True)
    await seam.conductor.submit(
        job.key,
        TopicLine(
            message_id=job.message_id,
            from_id=job.from_id,
            text=file_marker_line(record_id, category),
            surface=Surface.DOCTOR_OPERATOR.value,
            ts=job.ts,
            file_id=job.file_id,
            file_kind=job.file_kind,
        ),
    )


async def handle_media(msg: Message, state: FSMContext, seam: DoctorMediaSeam) -> None:
    """Dispatch an inbound non-text message (f7 §4.13 + f8b §4.9): voice →
    transcript line; captioned media → line carrying its file; bare file →
    captured glance line; anything with no file → log-and-ignore."""
    assert msg.from_user is not None
    assert msg.bot is not None
    topic = await seam.dialog.case_for_topic(
        chat_id=msg.chat.id, thread_id=msg.message_thread_id
    )
    if topic is None:
        return
    key = TopicKey(chat_id=msg.chat.id, thread_id=msg.message_thread_id)
    if msg.voice is not None or msg.video_note is not None:
        file_id = msg.voice.file_id if msg.voice else msg.video_note.file_id  # type: ignore[union-attr]
        mime = "audio/ogg" if msg.voice else "video/mp4"
        _spawn_media_task(
            _transcribe_and_submit(
                msg.bot,
                seam,
                _MediaJob(
                    key=key,
                    message_id=msg.message_id,
                    from_id=msg.from_user.id,
                    file_id=file_id,
                    file_kind="voice",
                    mime=mime,
                    contact_id=topic.case.contact_id,
                    ts=now_tashkent().isoformat(),
                ),
            )
        )
        return
    caption = (msg.caption or "").strip()
    media = _captioned_media_of(msg)
    if caption and media is not None:
        force_ru()
        await _retire_live_keyboards(msg, state)
        file_id, file_kind = media
        await seam.conductor.submit(
            key,
            TopicLine(
                message_id=msg.message_id,
                from_id=msg.from_user.id,
                text=caption,
                surface=Surface.DOCTOR_OPERATOR.value,
                ts=now_tashkent().isoformat(),
                file_id=file_id,
                file_kind=file_kind,
            ),
            urgent=await is_direct_address(msg),
        )
        return
    if media is not None:
        # f8b §4.9: a bare file (no caption) — capture + classify + glance
        # marker, through a SUPERVISED fire-and-forget task (>500 ms rule).
        force_ru()
        await _retire_live_keyboards(msg, state)
        file_id, file_kind = media
        _spawn_media_task(
            _capture_bare_file(
                msg.bot,
                seam,
                _MediaJob(
                    key=key,
                    message_id=msg.message_id,
                    from_id=msg.from_user.id,
                    file_id=file_id,
                    file_kind=file_kind,
                    mime=_bare_file_mime(msg, file_kind),
                    contact_id=topic.case.contact_id,
                    ts=now_tashkent().isoformat(),
                ),
            )
        )
        return
    logger.info(
        "doctor_dialog_media_ignored",
        chat_id=msg.chat.id,
        thread_id=msg.message_thread_id,
        content_type=msg.content_type,
    )
