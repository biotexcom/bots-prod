"""The shared bare-file capture→glance seam (f8c row 30, extracted from the doctor
media path). A bare (or captioned) file dropped into an observed topic becomes ONE
`file_marker_line` input line: download → total-capture + AWAITED classify → submit
the glance marker to the per-topic conductor. A capture failure degrades to an
id-less `[file] unclassified` line + an error-topic page — the thread stays
observed either way (the voice-degrade precedent). Both the doctor operator topic
and the lab General thread consume it (PLACE rule 2)."""

from __future__ import annotations

import contextlib
import os
import tempfile
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import structlog

from libs.files.markers import file_marker_line
from libs.flows.topic_turns import TopicLine
from libs.models.enums import FileCategory

if TYPE_CHECKING:
    from aiogram import Bot

    from libs.files.capture import FileCaptureService
    from libs.flows.topic_turns import TopicKey, TopicTurnConductor
    from libs.models.enums import FileSource

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class BareFileJob:
    """One inbound bare file's identity — the seam's whole input."""

    key: TopicKey
    message_id: int
    from_id: int
    file_id: str
    file_kind: str
    mime: str
    surface: str
    ts: str
    contact_id: int | None = None
    caption: str | None = None


async def capture_and_submit_bare_file(
    bot: Bot,
    capture: FileCaptureService,
    conductor: TopicTurnConductor,
    job: BareFileJob,
    *,
    source: FileSource,
    on_captured: Callable[[int | None, FileCategory], Awaitable[None]] | None = None,
    captured_event: str = "bare_file_captured",
    failed_event: str = "bare_file_capture_failed",
) -> None:
    """Download → total-capture + AWAITED classify → submit the glance marker line.
    `on_captured` (record id + category, fired even on failure with UNCLASSIFIED)
    runs BEFORE the submit — the lab General path uses it to stash `pending_files`.
    A caption, when present, is appended to the marker after one space. The log
    event names are per-surface analytics keys (doctor vs lab keep their own)."""
    # mkstemp, not a file_id-derived name: sanitized-truncated ids can collide
    # across concurrent downloads (post-work pre-mortem) — two jobs would then
    # capture each other's bytes.
    fd, scratch_name = tempfile.mkstemp(prefix="bare_file_", suffix=".bin")
    os.close(fd)
    scratch = Path(scratch_name)
    record_id: int | None = None
    category = FileCategory.UNCLASSIFIED
    try:
        file = await bot.get_file(job.file_id)
        await bot.download(file, destination=str(scratch))
        captured = await capture.capture_and_classify(
            local_path=scratch,
            file_id=job.file_id,
            source=source,
            contact_id=job.contact_id,
            created_by=job.from_id,
            mime=job.mime,
        )
        record_id, category = captured.record_id, captured.category
        logger.info(
            captured_event,
            surface=job.surface,
            contact_id=job.contact_id,
            files_row_id=record_id,
            category=category.value,
        )
    except Exception:
        logger.exception(
            failed_event,
            surface=job.surface,
            chat_id=job.key.chat_id,
            thread_id=job.key.thread_id,
            contact_id=job.contact_id,
        )
    finally:
        with contextlib.suppress(OSError):
            scratch.unlink(missing_ok=True)
    if on_captured is not None:
        try:
            await on_captured(record_id, category)
        except Exception:
            # The stash is advisory (a later relay just won't attach the file);
            # the submit below is the thread's ONLY observation guarantee — a
            # stash failure must never cost the marker.
            logger.exception(
                "bare_file_on_captured_failed",
                surface=job.surface,
                chat_id=job.key.chat_id,
                thread_id=job.key.thread_id,
                files_row_id=record_id,
            )
    text = file_marker_line(record_id, category)
    if job.caption:
        text = f"{text} {job.caption}"
    await conductor.submit(
        job.key,
        TopicLine(
            message_id=job.message_id,
            from_id=job.from_id,
            text=text,
            surface=job.surface,
            ts=job.ts,
            file_id=job.file_id,
            file_kind=job.file_kind,
        ),
    )
