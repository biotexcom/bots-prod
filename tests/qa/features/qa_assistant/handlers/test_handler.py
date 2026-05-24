from __future__ import annotations

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, MagicMock

from qa.features.qa_assistant.handlers.handler import on_question_logic
from libs.services.claude_process_manager import StreamEvent


async def test_normal_answer() -> None:
    async def fake_send(tid: int, question: str) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="thinking", text="Hmm")
        yield StreamEvent(kind="text", text="Hello world")
        yield StreamEvent(kind="end", text="Hello world")

    pm = AsyncMock()
    pm.send = fake_send
    pm.is_alive.return_value = True
    qa_session = AsyncMock()
    bot = AsyncMock()
    sent_msg = MagicMock()
    sent_msg.message_id = 999
    bot.send_message.return_value = sent_msg

    await on_question_logic(
        telegram_id=42,
        question="How?",
        bot=bot,
        process_manager=pm,
        qa_session=qa_session,
    )

    bot.send_chat_action.assert_awaited()
    bot.send_message.assert_awaited_once()
    call_kwargs = bot.send_message.call_args.kwargs
    assert "Hello world" in call_kwargs["text"]
    qa_session.add_msg_id.assert_awaited_once_with(42, 999)


async def test_error_result_shows_error_message() -> None:
    async def fake_send(tid: int, question: str) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="error", text="session limit hit")

    pm = AsyncMock()
    pm.send = fake_send
    qa_session = AsyncMock()
    bot = AsyncMock()
    sent_msg = MagicMock()
    sent_msg.message_id = 998
    bot.send_message.return_value = sent_msg

    await on_question_logic(
        telegram_id=42,
        question="Q",
        bot=bot,
        process_manager=pm,
        qa_session=qa_session,
    )

    bot.send_message.assert_awaited_once()
    call_kwargs = bot.send_message.call_args.kwargs
    assert "⚠️" in call_kwargs["text"]


async def test_truncates_long_answer() -> None:
    long_text = "x" * 5000

    async def fake_send(tid: int, question: str) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="text", text=long_text)
        yield StreamEvent(kind="end", text=long_text)

    pm = AsyncMock()
    pm.send = fake_send
    qa_session = AsyncMock()
    bot = AsyncMock()
    sent_msg = MagicMock()
    sent_msg.message_id = 997
    bot.send_message.return_value = sent_msg

    await on_question_logic(
        telegram_id=42,
        question="Q",
        bot=bot,
        process_manager=pm,
        qa_session=qa_session,
    )

    call_kwargs = bot.send_message.call_args.kwargs
    assert len(call_kwargs["text"]) <= 4096
    assert "⚠️" in call_kwargs["text"]


async def test_timeout_error() -> None:
    async def fake_send(tid: int, question: str) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="error", text="timeout")

    pm = AsyncMock()
    pm.send = fake_send
    qa_session = AsyncMock()
    bot = AsyncMock()
    sent_msg = MagicMock()
    sent_msg.message_id = 996
    bot.send_message.return_value = sent_msg

    await on_question_logic(
        telegram_id=42,
        question="Q",
        bot=bot,
        process_manager=pm,
        qa_session=qa_session,
    )

    call_kwargs = bot.send_message.call_args.kwargs
    assert "Claude" in call_kwargs["text"]
