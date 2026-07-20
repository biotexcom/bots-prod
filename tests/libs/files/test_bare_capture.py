"""libs.files.bare_capture — the shared bare-file capture→glance seam (f8c Task 6,
extracted from the doctor media path; the doctor + lab-General surfaces share it)."""

from unittest.mock import AsyncMock

import pytest
import structlog.testing

from libs.files.bare_capture import BareFileJob, capture_and_submit_bare_file
from libs.files.capture import CaptureResult
from libs.flows.topic_turns import TopicKey
from libs.models.enums import FileCategory, FileSource
from libs.vision.reader import FileRef

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


def _job(**over: object) -> BareFileJob:
    base: dict[str, object] = {
        "key": TopicKey(chat_id=-100, thread_id=7),
        "message_id": 55,
        "from_id": 42,
        "file_id": "doc-1",
        "file_kind": "document",
        "mime": "application/pdf",
        "surface": "doctor_operator",
        "ts": "2026-07-19T10:00:00+05:00",
    }
    base.update(over)
    return BareFileJob(**base)  # type: ignore[arg-type]


def _deps() -> tuple[AsyncMock, AsyncMock, AsyncMock]:
    bot = AsyncMock()
    capture = AsyncMock()
    capture.capture_and_classify.return_value = CaptureResult(
        FileRef(gs_uri="gs://b/k", mime="application/pdf", file_id="x"),
        77,
        FileCategory.ANALYSIS_FORM,
    )
    conductor = AsyncMock()
    return bot, capture, conductor


async def test_happy_path_captures_once_and_submits_the_marker() -> None:
    bot, capture, conductor = _deps()
    seen: list[tuple[int | None, FileCategory]] = []

    async def _on_captured(record_id: int | None, category: FileCategory) -> None:
        seen.append((record_id, category))

    await capture_and_submit_bare_file(
        bot,
        capture,
        conductor,
        _job(),
        source=FileSource.DOCTOR,
        on_captured=_on_captured,
    )
    capture.capture_and_classify.assert_awaited_once()
    assert capture.capture_and_classify.await_args.kwargs["source"] is FileSource.DOCTOR
    assert seen == [(77, FileCategory.ANALYSIS_FORM)]  # on_captured fired pre-submit
    conductor.submit.assert_awaited_once()
    key, line = conductor.submit.await_args.args
    assert key == TopicKey(chat_id=-100, thread_id=7)
    assert line.text == "[file f77] analysis_form"
    assert line.file_id == "doc-1" and line.file_kind == "document"


async def test_caption_is_appended_after_one_space() -> None:
    bot, capture, conductor = _deps()
    await capture_and_submit_bare_file(
        bot, capture, conductor, _job(caption="анализы дочки"), source=FileSource.LAB
    )
    line = conductor.submit.await_args.args[1]
    assert line.text == "[file f77] analysis_form анализы дочки"


async def test_capture_failure_degrades_to_idless_marker_and_pages() -> None:
    bot, capture, conductor = _deps()
    capture.capture_and_classify.side_effect = RuntimeError("cloud down")
    with structlog.testing.capture_logs() as logs:
        await capture_and_submit_bare_file(
            bot,
            capture,
            conductor,
            _job(),
            source=FileSource.DOCTOR,
            failed_event="doctor_bare_file_capture_failed",
        )
    line = conductor.submit.await_args.args[1]
    assert line.text == "[file] unclassified"  # thread stays observed
    assert any(e["event"] == "doctor_bare_file_capture_failed" for e in logs)
