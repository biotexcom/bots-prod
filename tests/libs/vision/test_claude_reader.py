"""ClaudeVisionReader — Claude path + video montage (mocked manager)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from libs.llm.engine.claude_process_manager import ClaudeProcessManager, StreamEvent
from libs.models.enums import Surface
from libs.vision.claude_reader import ClaudeVisionReader
from libs.vision.errors import InfraErrorCause
from libs.vision.reader import FileRef


async def test_claude_fallback_reads_via_process_manager(tmp_path: Path) -> None:
    f = tmp_path / "f.pdf"
    f.write_bytes(b"pdf")

    async def _gen(*a: object, **k: object) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="end", text='{"doc_type":"passport","fields":{}}')

    mgr = AsyncMock(spec=ClaudeProcessManager)
    mgr.send.side_effect = _gen
    reader = ClaudeVisionReader(manager=mgr, blob=AsyncMock())
    facts = await reader.read(
        ref=FileRef(gs_uri="gs://b/k", mime="application/pdf", local_path=f),
        prompt="read",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    assert facts.doc_type == "passport"
    # Claude usage is NOT tracked — only Gemini writes llm_usage (owner, 2026-07-03).


async def test_claude_fallback_montages_video(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    v = tmp_path / "v.mp4"
    v.write_bytes(b"vid")
    montage = tmp_path / "m.jpg"
    montage.write_bytes(b"x")
    monkeypatch.setattr(
        "libs.vision.claude_reader.extract_montage",
        AsyncMock(return_value=montage),
    )

    async def _gen(*a: object, **k: object) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="end", text='{"doc_type":"ultrasound","fields":{}}')

    mgr = AsyncMock(spec=ClaudeProcessManager)
    mgr.send.side_effect = _gen
    reader = ClaudeVisionReader(manager=mgr, blob=AsyncMock())
    facts = await reader.read(
        ref=FileRef(gs_uri="gs://b/v", mime="video/mp4", local_path=v),
        prompt="read",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    assert facts.doc_type == "ultrasound"


async def test_claude_fallback_downloads_when_no_local_path(tmp_path: Path) -> None:
    async def _gen(*a: object, **k: object) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="end", text='{"doc_type":"conclusion","fields":{}}')

    mgr = AsyncMock(spec=ClaudeProcessManager)
    mgr.send.side_effect = _gen
    blob = AsyncMock()
    reader = ClaudeVisionReader(manager=mgr, blob=blob)
    facts = await reader.read(
        ref=FileRef(gs_uri="gs://b/k", mime="application/pdf", local_path=None),
        prompt="read",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    blob.download.assert_awaited_once()
    assert facts.doc_type == "conclusion"


async def test_claude_fallback_no_source_is_unreadable() -> None:
    # Production-reachable: a GCS-upload failure leaves the DB row with gs_uri=NULL
    # and the DocumentReaderService always builds the FileRef with local_path=None
    # → neither source. Bail to `unreadable` without touching Claude.
    mgr = AsyncMock(spec=ClaudeProcessManager)
    reader = ClaudeVisionReader(manager=mgr, blob=AsyncMock())
    facts = await reader.read(
        ref=FileRef(gs_uri=None, mime="application/pdf", local_path=None),
        prompt="read",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    assert facts.doc_type == "unreadable"
    assert facts.parse_ok is False
    mgr.send.assert_not_called()


async def test_claude_fallback_gcs_download_error_is_unreadable() -> None:
    # A transient GCS download failure must NOT escape the vision layer — the
    # read_file tool is contracted to get a structured `unreadable`, never a crash.
    from google.api_core.exceptions import GoogleAPIError

    mgr = AsyncMock(spec=ClaudeProcessManager)
    blob = AsyncMock()
    blob.download.side_effect = GoogleAPIError("gcs 503")
    reader = ClaudeVisionReader(manager=mgr, blob=blob)
    facts = await reader.read(
        ref=FileRef(gs_uri="gs://b/k", mime="application/pdf", local_path=None),
        prompt="read",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    assert facts.doc_type == "unreadable"
    assert facts.parse_ok is False
    mgr.send.assert_not_called()


async def test_claude_fallback_stream_error_is_unreadable(tmp_path: Path) -> None:
    f = tmp_path / "f.pdf"
    f.write_bytes(b"pdf")

    async def _gen(*a: object, **k: object) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="error", text="claude down")

    mgr = AsyncMock(spec=ClaudeProcessManager)
    mgr.send.side_effect = _gen
    reader = ClaudeVisionReader(manager=mgr, blob=AsyncMock())
    facts = await reader.read(
        ref=FileRef(gs_uri="gs://b/k", mime="application/pdf", local_path=f),
        prompt="read",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    assert facts.doc_type == "unreadable"
    assert facts.parse_ok is False


# ---- 1d Task 19: stream-error causes via classify_error ----------------------

from types import SimpleNamespace  # noqa: E402
from unittest.mock import AsyncMock  # noqa: E402,F811


async def _stream_error_facts(error_text: str):  # type: ignore[no-untyped-def]
    manager = AsyncMock()

    async def _send(tid, prompt, **kw):  # type: ignore[no-untyped-def]
        yield SimpleNamespace(kind="error", text=error_text)

    manager.send = _send
    reader = ClaudeVisionReader(manager=manager, blob=AsyncMock())
    return await reader.read(
        ref=FileRef(
            gs_uri=None,
            mime="image/jpeg",
            local_path=Path("/tmp/x.jpg"),
            file_id="F",
        ),
        prompt="p",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )


async def test_stream_error_generic_is_claude_stream(tmp_path: Path) -> None:
    facts = await _stream_error_facts("overloaded 529")
    assert facts.infra_error is InfraErrorCause.CLAUDE_STREAM


async def test_stream_error_credit_maps_to_credit() -> None:
    facts = await _stream_error_facts("credit balance exhausted")
    assert facts.infra_error is InfraErrorCause.CREDIT


async def test_stream_error_auth_maps_to_auth() -> None:
    facts = await _stream_error_facts("auth expired — run /login")
    assert facts.infra_error is InfraErrorCause.AUTH


async def test_run_prepends_shared_preamble_agentic(tmp_path: Path) -> None:
    # fix-4 §4.5а probe B: without the JSON preamble a successful Claude
    # read returns markdown → parse_ok=False → false `unreadable`.
    from libs.vision.prompt import NEUTRAL_VISION_PROMPT

    f = tmp_path / "f.bin"
    f.write_bytes(b"x")
    captured: dict[str, str] = {}

    async def _gen(tid: int, prompt: str, **kw: object) -> AsyncIterator[StreamEvent]:
        captured["prompt"] = prompt
        yield StreamEvent(kind="end", text='{"doc_type":"passport","fields":{}}')

    mgr = AsyncMock(spec=ClaudeProcessManager)
    mgr.send.side_effect = _gen
    reader = ClaudeVisionReader(manager=mgr, blob=AsyncMock())
    await reader.read(
        ref=FileRef(gs_uri=None, mime="application/octet-stream", local_path=f),
        prompt="read it",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    assert captured["prompt"].startswith(NEUTRAL_VISION_PROMPT)
    assert "read it" in captured["prompt"]
    assert f"The file to read is on disk at: {f}" in captured["prompt"]
