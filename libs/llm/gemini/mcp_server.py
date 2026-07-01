"""Stdio MCP server exposing ONE tool, `gemini_review`, to Claude-Code during
the dev cycle (design §4.5). SEPARATE from the bot's in-process SDK MCP server
(`libs/llm/mcp/`) — different transport (stdio) and consumer (Claude-Code).
Run: `uv run python -m libs.llm.gemini.mcp_server`."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import structlog
from aiogram import Bot
from mcp.server.fastmcp import FastMCP

from libs.core.config import get_settings
from libs.llm.engine.claude_process_manager import _read_brain
from libs.llm.gemini.client import build_gemini_client
from libs.llm.gemini.config import GeminiConfig

# Import UNDER an alias — the MCP tool below is named `gemini_review` (the tool
# name Claude-Code calls), so importing the delegate under the same name would
# shadow it and make run_review call the tool wrapper (infinite recursion).
from libs.llm.gemini.review import gemini_review as _run_gemini_review
from libs.llm.gemini.schema import GeminiReviewError, ReviewInput, ReviewResult
from libs.telegram.telegram_error_handler import setup_telegram_error_handler
from libs.templates.claude_banners import ClaudeBannerTemplates, log_claude_error

logger = structlog.get_logger(__name__)

mcp = FastMCP("gemini-reviewer")


def _attach_error_topic() -> None:
    """Route this subprocess's ERROR+ logs to the SAME Telegram error topic the
    bot uses, so a failed review is visible for fast triage (owner: MANDATORY).
    Reuses setup_telegram_error_handler (hooks the root logger); it no-ops when
    the topic ids are 0 (test/unconfigured). Best-effort — a dev tool."""
    settings = get_settings()
    if not settings.error_topic_group_id or not settings.error_topic_id:
        return
    bot = Bot(token=settings.bot_token)
    setup_telegram_error_handler(
        bot, settings.error_topic_group_id, settings.error_topic_id
    )


@lru_cache(maxsize=1)
def _client_singleton() -> object:
    return build_gemini_client(get_settings())


@lru_cache(maxsize=1)
def _brain_singleton() -> str:
    return _read_brain(get_settings().gemini_reviewer_project_path, common=())


async def run_review(
    document: str,
    diff: str,
    rules: str,
    self_review: str,
    *,
    phase: str = "",
    stage: str = "",
) -> ReviewResult:
    """The testable core: assemble ReviewInput + inject deps + delegate."""
    settings = get_settings()
    logger.info(
        "gemini_tool_called",
        phase=phase,
        stage=stage,
        doc_len=len(document),
        diff_len=len(diff),
        rules_len=len(rules),
        self_review_len=len(self_review),
    )
    # Resolve the client + brain up front. A missing GCP config (empty
    # project/creds → ValueError) or an unreadable brain (FileNotFoundError ⊂
    # OSError) would otherwise crash raw, OUTSIDE review.gemini_review's
    # try/except — bypassing the classify+log choke point that feeds the error
    # topic. Route them the same way so a failure ALWAYS surfaces, then degrade
    # to the documented "review skipped" contract (GeminiReviewError).
    try:
        client = _client_singleton()
        brain = _brain_singleton()
    except (ValueError, OSError) as exc:
        log_claude_error(
            ClaudeBannerTemplates.classify_error(str(exc)),
            "gemini_review_failed",
            phase=phase,
            stage=stage,
            error=str(exc),
            kind=type(exc).__name__,
        )
        raise GeminiReviewError(str(exc)) from exc
    return await _run_gemini_review(
        ReviewInput(document=document, diff=diff, rules=rules, self_review=self_review),
        client=client,
        config=GeminiConfig(),
        model=settings.gemini_model,
        ledger_path=Path(settings.gemini_ledger_path),
        phase=phase,
        stage=stage,
        brain=brain,
    )


@mcp.tool()
async def gemini_review(
    document: str,
    diff: str,
    rules: str,
    self_review: str,
    phase: str = "",
    stage: str = "",
) -> ReviewResult:
    """Cross-vendor independent review of a design/plan doc. Returns typed
    findings; the caller verifies each by evidence and never auto-applies."""
    return await run_review(
        document, diff, rules, self_review, phase=phase, stage=stage
    )


if __name__ == "__main__":
    _attach_error_topic()  # ERROR+ → Telegram error topic (owner: MANDATORY)
    mcp.run()
