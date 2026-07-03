"""ClaudeVisionReader fallback — Opus path + video montage (mocked manager)."""

from __future__ import annotations

from unittest.mock import AsyncMock

from libs.llm.engine.claude_process_manager import ClaudeProcessManager, StreamEvent
from libs.vision.claude_reader import ClaudeVisionReader
from libs.vision.reader import FileRef


async def test_claude_fallback_reads_via_process_manager(tmp_path) -> None:
    f = tmp_path / "f.pdf"
    f.write_bytes(b"pdf")

    async def _gen(*a, **k):
        yield StreamEvent(kind="end", text='{"doc_type":"passport","fields":{}}')

    mgr = AsyncMock(spec=ClaudeProcessManager)
    mgr.send.side_effect = _gen
    recorder = AsyncMock()
    reader = ClaudeVisionReader(manager=mgr, blob=AsyncMock(), recorder=recorder)
    facts = await reader.read(
        ref=FileRef(gs_uri="gs://b/k", mime="application/pdf", size=1, local_path=f),
        prompt="read",
        telegram_id=1,
        contact_id=None,
        surface="lab_operator",
    )
    assert facts.doc_type == "passport"
    recorder.record.assert_awaited_once()
    assert recorder.record.call_args.kwargs["provider"] == "claude"


async def test_claude_fallback_montages_video(tmp_path, monkeypatch) -> None:
    v = tmp_path / "v.mp4"
    v.write_bytes(b"vid")
    montage = tmp_path / "m.jpg"
    montage.write_bytes(b"x")
    monkeypatch.setattr(
        "libs.vision.claude_reader.extract_montage",
        AsyncMock(return_value=montage),
    )

    async def _gen(*a, **k):
        yield StreamEvent(kind="end", text='{"doc_type":"ultrasound","fields":{}}')

    mgr = AsyncMock(spec=ClaudeProcessManager)
    mgr.send.side_effect = _gen
    reader = ClaudeVisionReader(manager=mgr, blob=AsyncMock(), recorder=AsyncMock())
    facts = await reader.read(
        ref=FileRef(gs_uri="gs://b/v", mime="video/mp4", size=1, local_path=v),
        prompt="read",
        telegram_id=1,
        contact_id=None,
        surface="lab_operator",
    )
    assert facts.doc_type == "ultrasound"


async def test_claude_fallback_downloads_when_no_local_path(tmp_path) -> None:
    async def _gen(*a, **k):
        yield StreamEvent(kind="end", text='{"doc_type":"conclusion","fields":{}}')

    mgr = AsyncMock(spec=ClaudeProcessManager)
    mgr.send.side_effect = _gen
    blob = AsyncMock()
    reader = ClaudeVisionReader(manager=mgr, blob=blob, recorder=AsyncMock())
    facts = await reader.read(
        ref=FileRef(gs_uri="gs://b/k", mime="application/pdf", size=1, local_path=None),
        prompt="read",
        telegram_id=1,
        contact_id=None,
        surface="lab_operator",
    )
    blob.download.assert_awaited_once()
    assert facts.doc_type == "conclusion"


async def test_claude_fallback_stream_error_is_unreadable(tmp_path) -> None:
    f = tmp_path / "f.pdf"
    f.write_bytes(b"pdf")

    async def _gen(*a, **k):
        yield StreamEvent(kind="error", text="claude down")

    mgr = AsyncMock(spec=ClaudeProcessManager)
    mgr.send.side_effect = _gen
    reader = ClaudeVisionReader(manager=mgr, blob=AsyncMock(), recorder=AsyncMock())
    facts = await reader.read(
        ref=FileRef(gs_uri="gs://b/k", mime="application/pdf", size=1, local_path=f),
        prompt="read",
        telegram_id=1,
        contact_id=None,
        surface="lab_operator",
    )
    assert facts.doc_type == "unreadable"
    assert facts.parse_ok is False
