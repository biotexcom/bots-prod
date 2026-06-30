"""§11.2: on the TYPED path, when the tool delivered the file, on_question_logic
does NOT send Claude's final_text as a second message; it tracks the file id.
On failure/empty (no file delivered) it DOES still reply (no silent owner)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from apps.qa.features.qa_assistant.handlers.handler import on_question_logic
from apps.qa.features.qa_assistant.states import QASg
from libs.llm.mcp.registry import ToolContext, ToolSignals
from libs.models.enums import ManagerRole


def _ctx(signals: ToolSignals) -> ToolContext:
    return ToolContext(
        telegram_id=7,
        role=ManagerRole.OWNER,
        bot=AsyncMock(),
        container=AsyncMock(),
        signals=signals,
    )


@pytest.mark.asyncio
async def test_suppresses_second_message_when_file_delivered() -> None:
    signals = ToolSignals()
    signals.delivered_message_id = 555
    state = AsyncMock()
    state.get_state.return_value = QASg.waiting_response.state
    qa_session = AsyncMock()
    with (
        patch(
            "apps.qa.features.qa_assistant.handlers.handler.run_once",
            AsyncMock(return_value=("Отчёт готов — файл выше!", None)),
        ),
        patch(
            "apps.qa.features.qa_assistant.handlers.handler.send_llm_text",
            AsyncMock(),
        ) as send,
    ):
        await on_question_logic(
            telegram_id=7,
            question="за июнь",
            bot=AsyncMock(),
            process_manager=AsyncMock(),
            qa_session=qa_session,
            state=state,
            tool_context=_ctx(signals),
        )
    send.assert_not_awaited()  # no second bubble
    qa_session.add_msg_id.assert_any_await(7, 555)  # file id tracked


@pytest.mark.asyncio
async def test_failure_still_replies_when_no_file_delivered() -> None:
    signals = ToolSignals()  # delivered_message_id stays None (file failed)
    state = AsyncMock()
    state.get_state.return_value = QASg.waiting_response.state
    with (
        patch(
            "apps.qa.features.qa_assistant.handlers.handler.run_once",
            AsyncMock(
                return_value=("Не удалось собрать отчёт, попробуйте позже.", None)
            ),
        ),
        patch(
            "apps.qa.features.qa_assistant.handlers.handler.send_llm_text",
            AsyncMock(return_value=[]),
        ) as send,
    ):
        await on_question_logic(
            telegram_id=7,
            question="за июнь",
            bot=AsyncMock(),
            process_manager=AsyncMock(),
            qa_session=AsyncMock(),
            state=state,
            tool_context=_ctx(signals),
        )
    send.assert_awaited()  # apology reaches the owner (no silent owner)
