from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from structlog.testing import capture_logs

from apps.potential.errors import ReportBuildError
from apps.potential.models.report import ReportFile
from apps.qa.features.qa_assistant.handlers.report_handler import (
    build_and_send,
    show_picker,
)


def _message() -> AsyncMock:
    msg = AsyncMock()
    return msg


async def test_show_picker_edits_to_period_title() -> None:
    msg = _message()
    await show_picker(msg)
    msg.bot.edit_message_text.assert_awaited_once()
    text = msg.bot.edit_message_text.call_args.args[0]
    assert "Отчёт по Потенциальным" in text


async def test_pick_non_empty_sends_document() -> None:
    msg = _message()
    bot = AsyncMock()
    bot.send_document.return_value = MagicMock(message_id=555)
    svc = AsyncMock()
    svc.build_file.return_value = ReportFile(
        filename="Потенциальные_2026-06.xlsx", data=b"xlsx"
    )
    qa_session = AsyncMock()

    await build_and_send(
        telegram_id=42,
        kind="this_month",
        bot=bot,
        message=msg,
        report_service=svc,
        qa_session=qa_session,
    )

    bot.send_document.assert_awaited_once()
    doc = bot.send_document.call_args.args[1]
    assert doc.filename == "Потенциальные_2026-06.xlsx"
    qa_session.add_msg_id.assert_awaited_once_with(42, 555)


async def test_pick_empty_sends_text_no_document() -> None:
    msg = _message()
    bot = AsyncMock()
    svc = AsyncMock()
    svc.build_file.return_value = None
    qa_session = AsyncMock()

    await build_and_send(
        telegram_id=42,
        kind="today",
        bot=bot,
        message=msg,
        report_service=svc,
        qa_session=qa_session,
    )

    bot.send_document.assert_not_called()
    bot.send_message.assert_awaited()  # the empty short text


@pytest.mark.asyncio
async def test_pick_build_failure_replies_fallback_and_logs() -> None:
    msg = _message()
    bot = AsyncMock()
    svc = AsyncMock()
    svc.build_file.side_effect = ReportBuildError("boom")
    qa_session = AsyncMock()

    with capture_logs() as logs:
        await build_and_send(
            telegram_id=42,
            kind="last_month",
            bot=bot,
            message=msg,
            report_service=svc,
            qa_session=qa_session,
        )

    bot.send_document.assert_not_called()
    bot.send_message.assert_awaited()  # fallback reply — never silent
    assert "report_failed" in {e["event"] for e in logs}


@pytest.mark.asyncio
async def test_pick_send_failure_repaints_home_and_logs() -> None:
    # A TelegramAPIError on the send must not strand the manager on the
    # «building…» placeholder: log report_send_failed and repaint Home (finally).
    from aiogram.exceptions import TelegramAPIError
    from aiogram.methods import GetMe

    msg = _message()
    bot = AsyncMock()
    bot.send_document.side_effect = TelegramAPIError(method=GetMe(), message="down")
    svc = AsyncMock()
    svc.build_file.return_value = ReportFile(filename="r.xlsx", data=b"x")
    qa_session = AsyncMock()

    with capture_logs() as logs:
        await build_and_send(
            telegram_id=42,
            kind="today",
            bot=bot,
            message=msg,
            report_service=svc,
            qa_session=qa_session,
        )

    assert "report_send_failed" in {e["event"] for e in logs}
    msg.bot.edit_message_text.assert_awaited()  # back_to_home ran (placeholder cleared)
