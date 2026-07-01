from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from libs.llm.gemini import mcp_server
from libs.llm.gemini.schema import GeminiReviewError, ReviewInput, ReviewResult


def _result() -> ReviewResult:
    return ReviewResult(
        findings=[],
        strengths=[],
        disagreements_with_author=[],
        verdict="approved",
    )


async def test_run_review_builds_input_and_delegates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, object] = {}

    async def _fake_review(inp: ReviewInput, **kw: object) -> ReviewResult:
        seen["inp"] = inp
        seen["brain"] = kw["brain"]
        return _result()

    monkeypatch.setattr(mcp_server, "_client_singleton", lambda: object())
    monkeypatch.setattr(mcp_server, "_brain_singleton", lambda: "BRAIN")
    monkeypatch.setattr(mcp_server, "_run_gemini_review", _fake_review)

    out = await mcp_server.run_review(
        document="D",
        diff="F",
        rules="R",
        self_review="S",
        phase="ph",
        stage="§6",
    )
    assert out.verdict == "approved"
    assert seen["inp"] == ReviewInput(
        document="D", diff="F", rules="R", self_review="S"
    )
    assert seen["brain"] == "BRAIN"


async def test_run_review_propagates_review_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _boom(inp: ReviewInput, **kw: object) -> ReviewResult:
        raise GeminiReviewError("gemini down")

    monkeypatch.setattr(mcp_server, "_client_singleton", lambda: object())
    monkeypatch.setattr(mcp_server, "_brain_singleton", lambda: "BRAIN")
    monkeypatch.setattr(mcp_server, "_run_gemini_review", _boom)
    with pytest.raises(GeminiReviewError):
        await mcp_server.run_review(
            document="D",
            diff="F",
            rules="R",
            self_review="S",
        )


@pytest.mark.parametrize(
    ("failing", "exc"),
    [
        ("_client_singleton", ValueError("GEMINI_PROJECT is empty")),
        ("_brain_singleton", FileNotFoundError("no CLAUDE.md")),
    ],
)
async def test_run_review_surfaces_precall_failures(
    failing: str, exc: Exception, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A missing GCP config (ValueError) or unreadable brain (OSError) is
    # resolved BEFORE review.gemini_review's try/except; run_review must still
    # classify+log it (→ error topic) and degrade to GeminiReviewError, not
    # crash raw.
    logged: list[str] = []
    monkeypatch.setattr(
        mcp_server,
        "log_claude_error",
        lambda classified, event, **kw: logged.append(event),
    )
    monkeypatch.setattr(mcp_server, "_client_singleton", lambda: object())
    monkeypatch.setattr(mcp_server, "_brain_singleton", lambda: "BRAIN")

    def _boom() -> object:
        raise exc

    monkeypatch.setattr(mcp_server, failing, _boom)
    with pytest.raises(GeminiReviewError):
        await mcp_server.run_review(document="D", diff="F", rules="R", self_review="S")
    assert logged == ["gemini_review_failed"]


def test_mcp_json_registers_stdio_server() -> None:
    cfg = json.loads(Path(".mcp.json").read_text())
    server = cfg["mcpServers"]["gemini-reviewer"]
    assert server["type"] == "stdio"
    assert server["command"] == "uv"
    assert server["args"] == [
        "run",
        "python",
        "-m",
        "libs.llm.gemini.mcp_server",
    ]


def test_tool_is_registered_on_the_server() -> None:
    # FastMCP exposes registered tools; the review tool must be present so
    # Claude-Code can call it.
    names = {t.name for t in mcp_server.mcp._tool_manager.list_tools()}
    assert "gemini_review" in names


def test_attach_error_topic_noop_when_unconfigured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called: list[object] = []
    monkeypatch.setattr(
        mcp_server,
        "setup_telegram_error_handler",
        lambda *a, **k: called.append(a),
    )
    monkeypatch.setattr(
        mcp_server,
        "get_settings",
        lambda: SimpleNamespace(
            error_topic_group_id=0, error_topic_id=0, bot_token="x"
        ),
    )
    mcp_server._attach_error_topic()
    assert called == []  # 0 ids → no handler attached


def test_attach_error_topic_attaches_when_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, object] = {}
    monkeypatch.setattr(mcp_server, "Bot", lambda token: f"bot:{token}")
    monkeypatch.setattr(
        mcp_server,
        "setup_telegram_error_handler",
        lambda bot, gid, tid: seen.update(bot=bot, gid=gid, tid=tid),
    )
    monkeypatch.setattr(
        mcp_server,
        "get_settings",
        lambda: SimpleNamespace(
            error_topic_group_id=111, error_topic_id=222, bot_token="TKN"
        ),
    )
    mcp_server._attach_error_topic()
    assert seen == {"bot": "bot:TKN", "gid": 111, "tid": 222}
