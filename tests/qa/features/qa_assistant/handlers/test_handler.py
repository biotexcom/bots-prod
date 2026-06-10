from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from qa.features.qa_assistant.handlers.handler import on_question_logic
from qa.features.qa_assistant.states import QASg

# run_once owns the transient placeholder + animation (covered by
# tests/libs/services/test_claude_runner.py). These tests patch it to return a
# canned (text, error) so on_question_logic's render/lock logic is isolated.
_RUN_ONCE = "qa.features.qa_assistant.handlers.handler.run_once"


def _make_state() -> AsyncMock:
    state = AsyncMock()
    state.get_state.return_value = QASg.waiting_response.state
    return state


async def test_normal_answer() -> None:
    pm = AsyncMock()
    qa_session = AsyncMock()
    bot = AsyncMock()
    sent_msg = MagicMock()
    sent_msg.message_id = 999
    bot.send_message.return_value = sent_msg
    state = _make_state()

    with patch(_RUN_ONCE, AsyncMock(return_value=("Hello world", None))):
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
    pm = AsyncMock()
    qa_session = AsyncMock()
    bot = AsyncMock()
    sent_msg = MagicMock()
    sent_msg.message_id = 998
    bot.send_message.return_value = sent_msg
    state = _make_state()

    with patch(_RUN_ONCE, AsyncMock(return_value=("", "session limit hit"))):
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

    pm = AsyncMock()
    qa_session = AsyncMock()
    bot = AsyncMock()
    bot.send_message.side_effect = lambda **kw: MagicMock(message_id=1)
    state = _make_state()

    with patch(_RUN_ONCE, AsyncMock(return_value=(long_text, None))):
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
    pm = AsyncMock()
    qa_session = AsyncMock()
    bot = AsyncMock()
    sent_msg = MagicMock()
    sent_msg.message_id = 996
    bot.send_message.return_value = sent_msg
    state = _make_state()

    with patch(_RUN_ONCE, AsyncMock(return_value=("", "timeout"))):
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
    pm = AsyncMock()
    qa_session = AsyncMock()
    bot = AsyncMock()
    state = AsyncMock()
    state.get_state.return_value = "SomeOtherState:different"

    with patch(_RUN_ONCE, AsyncMock(return_value=("Answer", None))):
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

    pm = AsyncMock()
    qa_session = AsyncMock()
    bot = AsyncMock()
    sent = MagicMock()
    sent.message_id = 1234
    bot.send_message.side_effect = [
        TelegramBadRequest(method=MagicMock(), message="can't parse entities"),
        sent,
    ]
    state = _make_state()

    with patch(_RUN_ONCE, AsyncMock(return_value=("a < b & c", None))):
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
