"""E2E: owner /start → assistant Home → report button → picker → .xlsx.

Boots the real dispatcher (call_bot trainee + qa + potential) against the mock
server. The owner sees ONLY the assistant; the report flow goes button → picker
→ document. Covers the happy path, the empty window (short text, no file), and a
build failure (bilingual fallback, never silent). Also locks the routing fix:
the owner's qa callbacks must reach qa BEFORE the trainee-only potential router
denies-and-swallows them.
"""

from __future__ import annotations

from unittest.mock import AsyncMock

import asyncpg
import pytest
from structlog.testing import capture_logs

from apps.potential.errors import ReportBuildError
from apps.potential.services.pipeline_report_service import PipelineReportService
from apps.qa.features.qa_assistant.report_view import ReportOpenCb
from libs.templates.report_picker import ReportPeriodCb
from tests.mock_server import MockTelegramBot

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]


def _home_visible(e2e_bot: MockTelegramBot) -> bool:
    return any(m.text and "Помощник" in m.text for m in e2e_bot.get_bot_messages())


def _last_text(e2e_bot: MockTelegramBot) -> str:
    last = e2e_bot.get_last_bot_message()
    return (last.text or "") if last is not None else ""


async def test_owner_report_happy_path(
    e2e_bot: MockTelegramBot, seed_owner_with_girls: object, test_pool: asyncpg.Pool
) -> None:
    del seed_owner_with_girls, test_pool
    await e2e_bot.send_message("/start")
    assert "Помощник" in _last_text(e2e_bot)

    await e2e_bot.click_button(ReportOpenCb().pack())
    assert "Отчёт по Потенциальным" in _last_text(e2e_bot)

    await e2e_bot.click_button(ReportPeriodCb(kind="this_month").pack())
    docs = e2e_bot.get_sent_documents()
    assert docs, "no document was sent"
    assert docs[-1].filename is not None
    assert docs[-1].filename.startswith("Потенциальные_")
    # working message returned to Home
    assert _home_visible(e2e_bot)


async def test_owner_report_empty_window_sends_text_no_file(
    e2e_bot: MockTelegramBot, seed_owner: object
) -> None:
    del seed_owner
    await e2e_bot.send_message("/start")
    await e2e_bot.click_button(ReportOpenCb().pack())
    await e2e_bot.click_button(ReportPeriodCb(kind="today").pack())

    assert e2e_bot.get_sent_documents() == []
    texts = [m.text for m in e2e_bot.get_bot_messages() if m.text]
    assert any("девушек нет" in t for t in texts)


async def test_owner_report_build_failure_replies_fallback(
    e2e_bot: MockTelegramBot,
    seed_owner_with_girls: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    del seed_owner_with_girls
    # __slots__ on the service → patch the method on the class, not the instance.
    monkeypatch.setattr(
        PipelineReportService,
        "build_file",
        AsyncMock(side_effect=ReportBuildError("boom")),
    )

    await e2e_bot.send_message("/start")
    await e2e_bot.click_button(ReportOpenCb().pack())
    with capture_logs() as logs:
        await e2e_bot.click_button(ReportPeriodCb(kind="this_month").pack())

    assert e2e_bot.get_sent_documents() == []
    texts = [m.text for m in e2e_bot.get_bot_messages() if m.text]
    assert any("Не получилось собрать отчёт" in t for t in texts)
    assert "report_failed" in {e["event"] for e in logs}
