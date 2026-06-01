from __future__ import annotations

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, MagicMock

from libs.services.claude_process_manager import StreamEvent
from qa.features.qa_assistant.handlers.handler import on_question_logic
from qa.features.qa_assistant.states import QASg


def _make_state() -> AsyncMock:
    state = AsyncMock()
    state.get_state.return_value = QASg.waiting_response.state
    return state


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
    state = _make_state()

    await on_question_logic(
        telegram_id=42,
        question="How?",
        bot=bot,
        process_manager=pm,
        qa_session=qa_session,
        state=state,
    )

    bot.send_message.assert_awaited_once()
    call_kwargs = bot.send_message.call_args.kwargs
    assert "Hello world" in call_kwargs["text"]
    qa_session.add_msg_id.assert_awaited_once_with(42, 999)
    state.set_state.assert_awaited_once_with(QASg.waiting_question)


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
    state = _make_state()

    await on_question_logic(
        telegram_id=42,
        question="Q",
        bot=bot,
        process_manager=pm,
        qa_session=qa_session,
        state=state,
    )

    bot.send_message.assert_awaited_once()
    call_kwargs = bot.send_message.call_args.kwargs
    assert "⚠️" in call_kwargs["text"]
    state.set_state.assert_awaited_once_with(QASg.waiting_question)


async def test_splits_long_answer_no_truncation() -> None:
    long_text = "\n".join("предложение " * 60 for _ in range(50))  # > 4096

    async def fake_send(tid: int, question: str) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="text", text=long_text)
        yield StreamEvent(kind="end", text=long_text)

    pm = AsyncMock()
    pm.send = fake_send
    qa_session = AsyncMock()
    bot = AsyncMock()
    bot.send_message.side_effect = lambda **kw: MagicMock(message_id=1)
    state = _make_state()

    await on_question_logic(
        telegram_id=42,
        question="Q",
        bot=bot,
        process_manager=pm,
        qa_session=qa_session,
        state=state,
    )

    assert bot.send_message.await_count >= 2
    for call in bot.send_message.await_args_list:
        assert len(call.kwargs["text"]) <= 4096
        assert "⚠️" not in call.kwargs["text"]  # no "answer truncated" suffix
    assert qa_session.add_msg_id.await_count == bot.send_message.await_count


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
    state = _make_state()

    await on_question_logic(
        telegram_id=42,
        question="Q",
        bot=bot,
        process_manager=pm,
        qa_session=qa_session,
        state=state,
    )

    call_kwargs = bot.send_message.call_args.kwargs
    assert "Claude" in call_kwargs["text"]


async def test_tab_switch_skips_response() -> None:
    async def fake_send(tid: int, question: str) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="text", text="Answer")
        yield StreamEvent(kind="end", text="Answer")

    pm = AsyncMock()
    pm.send = fake_send
    qa_session = AsyncMock()
    bot = AsyncMock()
    state = AsyncMock()
    state.get_state.return_value = "SomeOtherState:different"

    await on_question_logic(
        telegram_id=42,
        question="Q",
        bot=bot,
        process_manager=pm,
        qa_session=qa_session,
        state=state,
    )

    bot.send_message.assert_not_awaited()


async def test_html_parse_failure_falls_back_to_plain_and_delivers() -> None:
    from aiogram.exceptions import TelegramBadRequest

    async def fake_send(tid: int, question: str) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="text", text="a < b & c")
        yield StreamEvent(kind="end", text="a < b & c")

    pm = AsyncMock()
    pm.send = fake_send
    qa_session = AsyncMock()
    bot = AsyncMock()
    sent = MagicMock()
    sent.message_id = 1234
    bot.send_message.side_effect = [
        TelegramBadRequest(method=MagicMock(), message="can't parse entities"),
        sent,
    ]
    state = _make_state()

    await on_question_logic(
        telegram_id=42,
        question="Q",
        bot=bot,
        process_manager=pm,
        qa_session=qa_session,
        state=state,
    )

    assert bot.send_message.await_count == 2
    assert bot.send_message.await_args_list[1].kwargs["parse_mode"] is None
    qa_session.add_msg_id.assert_awaited_once_with(42, 1234)
    state.set_state.assert_awaited_once_with(QASg.waiting_question)
