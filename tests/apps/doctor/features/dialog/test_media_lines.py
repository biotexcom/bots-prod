"""f7 §4.13: voice → transcript line (supervised f&f); captioned media → a line
carrying its file; transcription failure degrades to the honest unavailable
line + an error-topic page."""

from __future__ import annotations

import asyncio
import contextlib
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import structlog.testing

from apps.doctor.features.dialog.handlers import _handle_media
from libs.vision.transcribe import (
    VOICE_TRANSCRIPT_PREFIX,
    VOICE_TRANSCRIPT_UNAVAILABLE,
)

pytestmark = [pytest.mark.asyncio]


def _msg(**over: Any) -> MagicMock:
    msg = MagicMock()
    msg.chat.id = -100_1
    msg.message_thread_id = 42
    msg.message_id = 700
    msg.from_user.id = 500
    msg.voice = None
    msg.video_note = None
    msg.photo = None
    msg.document = None
    msg.video = None
    msg.caption = None
    msg.bot = AsyncMock()
    buf = MagicMock()
    buf.read.return_value = b"OGGDATA"
    msg.bot.download.return_value = buf
    for k, v in over.items():
        setattr(msg, k, v)
    return msg


def _deps(transcript: str | None) -> tuple[AsyncMock, AsyncMock, AsyncMock]:
    dialog = AsyncMock()
    topic = MagicMock()
    topic.case.contact_id = 77
    dialog.case_for_topic.return_value = topic
    conductor = AsyncMock()
    transcriber = AsyncMock()
    transcriber.transcribe.return_value = transcript
    return dialog, conductor, transcriber


async def _settle(conductor: AsyncMock) -> None:
    for _ in range(200):
        if conductor.submit.await_count:
            return
        await asyncio.sleep(0.01)
    raise AssertionError("conductor.submit never called")


async def test_voice_message_enqueues_transcript_line() -> None:
    dialog, conductor, transcriber = _deps("салом хаммага")
    voice = MagicMock()
    voice.file_id = "v-1"
    msg = _msg(voice=voice)
    with structlog.testing.capture_logs() as logs:
        await _handle_media(msg, AsyncMock(), dialog, conductor, transcriber)
        await _settle(conductor)
    line = conductor.submit.await_args.args[1]
    assert line.text == f"{VOICE_TRANSCRIPT_PREFIX} салом хаммага"
    assert transcriber.transcribe.await_args.kwargs["mime"] == "audio/ogg"
    assert any(e["event"] == "voice_transcribed" for e in logs)


async def test_voice_failure_enqueues_unavailable_line_and_logs_error() -> None:
    dialog, conductor, transcriber = _deps(None)
    voice = MagicMock()
    voice.file_id = "v-1"
    msg = _msg(voice=voice)
    with structlog.testing.capture_logs() as logs:
        await _handle_media(msg, AsyncMock(), dialog, conductor, transcriber)
        await _settle(conductor)
    line = conductor.submit.await_args.args[1]
    assert line.text == VOICE_TRANSCRIPT_UNAVAILABLE
    assert any(e["event"] == "voice_transcribe_failed" for e in logs)


async def test_captioned_photo_enqueues_line_with_file_fields() -> None:
    dialog, conductor, transcriber = _deps(None)
    photo = MagicMock()
    photo.file_id = "p-9"
    msg = _msg(photo=[photo], caption="вот её анализ")
    state = AsyncMock()
    state.get_data.return_value = {}
    await _handle_media(msg, state, dialog, conductor, transcriber)
    line = conductor.submit.await_args.args[1]
    assert line.text == "вот её анализ"
    assert line.file_id == "p-9"
    assert line.file_kind == "photo"
    transcriber.transcribe.assert_not_awaited()


async def test_bare_file_still_ignored() -> None:
    dialog, conductor, transcriber = _deps(None)
    doc = MagicMock()
    doc.file_id = "d-1"
    msg = _msg(document=doc)  # NO caption
    with structlog.testing.capture_logs() as logs:
        await _handle_media(msg, AsyncMock(), dialog, conductor, transcriber)
    conductor.submit.assert_not_awaited()
    assert any(e["event"] == "doctor_dialog_media_ignored" for e in logs)


async def test_voice_download_exception_degrades_to_unavailable_line() -> None:
    # Post-work CR gap 5: the broad except around get_file/download/transcribe
    # was never exercised by an actual EXCEPTION (only a None transcript) —
    # the line must still land as the honest unavailable marker, never a lost
    # turn, and the failure must page the error topic.
    dialog, conductor, transcriber = _deps("unused")
    voice = MagicMock()
    voice.file_id = "v-broken"
    msg = _msg(voice=voice)
    msg.bot.get_file.side_effect = RuntimeError("network down")
    with structlog.testing.capture_logs() as logs:
        await _handle_media(msg, AsyncMock(), dialog, conductor, transcriber)
        await _settle(conductor)
    line = conductor.submit.await_args.args[1]
    assert line.text == VOICE_TRANSCRIPT_UNAVAILABLE
    assert any(e["event"] == "voice_transcribe_failed" for e in logs)


async def test_voice_task_supervisor_logs_escaped_exception() -> None:
    # Post-work CR gap 5b: the done-callback pages the error topic when the
    # spawned voice task itself dies outside the inner catch.
    from apps.doctor.features.dialog.handlers import _log_voice_task_failure

    async def _boom() -> None:
        raise RuntimeError("escaped")

    task = asyncio.get_running_loop().create_task(_boom())
    with contextlib.suppress(RuntimeError):
        await task
    with structlog.testing.capture_logs() as logs:
        _log_voice_task_failure(task)
    assert any(e["event"] == "voice_transcribe_task_failed" for e in logs)
