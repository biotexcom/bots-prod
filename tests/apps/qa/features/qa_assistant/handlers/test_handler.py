from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from apps.qa.features.qa_assistant.handlers.handler import on_question_logic
from apps.qa.features.qa_assistant.states import QASg

# run_once owns the transient placeholder + animation (covered by
# tests/libs/llm/engine/test_claude_runner.py). These tests patch it to return a
# canned (text, error) so on_question_logic's render/lock logic is isolated.
_RUN_ONCE = "apps.qa.features.qa_assistant.handlers.handler.run_once"


def _make_state() -> AsyncMock:
    state = AsyncMock()
    state.get_state.return_value = QASg.waiting_response.state
    return state


def _make_qa_session() -> AsyncMock:
    return AsyncMock()


async def test_normal_answer() -> None:
    pm = AsyncMock()
    qa_session = _make_qa_session()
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
    qa_session = _make_qa_session()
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
    # finally frees the lock even on the error path.
    state.set_state.assert_awaited_once_with(QASg.waiting_question)


async def test_unexpected_exception_sends_banner_and_frees_lock() -> None:
    # A bug inside the run (run_once raises) must STILL free the busy lock (the
    # silent-stub root cause, design §2.5) AND reply with the fallback banner —
    # never dead silence toward the user (logging.md §5). The exception is
    # logged once and does NOT propagate.
    pm = AsyncMock()
    qa_session = _make_qa_session()
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=1)
    state = _make_state()

    with patch(_RUN_ONCE, AsyncMock(side_effect=RuntimeError("boom"))):
        await on_question_logic(
            telegram_id=42,
            question="Q",
            bot=bot,
            process_manager=pm,
            qa_session=qa_session,
            state=state,
        )

    assert "⚠️" in bot.send_message.call_args.kwargs["text"]  # fallback banner
    state.set_state.assert_awaited_once_with(QASg.waiting_question)


async def test_empty_answer_shows_banner_and_frees_lock() -> None:
    pm = AsyncMock()
    qa_session = _make_qa_session()
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=1)
    state = _make_state()

    with patch(_RUN_ONCE, AsyncMock(return_value=("", None))):
        await on_question_logic(
            telegram_id=42,
            question="Q",
            bot=bot,
            process_manager=pm,
            qa_session=qa_session,
            state=state,
        )

    bot.send_message.assert_awaited_once()
    assert "⚠️" in bot.send_message.call_args.kwargs["text"]
    state.set_state.assert_awaited_once_with(QASg.waiting_question)


async def test_prompt_is_bare_question_memory_is_sdk_side() -> None:
    # Design §2.1: continuity is native session memory now — the prompt carries
    # ONLY the new question, never a dialogue preamble.
    pm = AsyncMock()
    qa_session = _make_qa_session()
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=1)
    state = _make_state()
    captured: list[str] = []

    async def _fake_run_once(
        _bot: object, _tid: object, _pm: object, prompt: str, **_kw: object
    ) -> tuple[str, None]:
        captured.append(prompt)
        return "Ответ", None

    with patch(_RUN_ONCE, _fake_run_once):
        await on_question_logic(
            telegram_id=42,
            question="вопрос менеджера",
            bot=bot,
            process_manager=pm,
            qa_session=qa_session,
            state=state,
        )

    assert captured == ["вопрос менеджера"]
    assert "ПРЕДЫДУЩИЙ ДИАЛОГ" not in captured[0]


async def test_splits_long_answer_no_truncation() -> None:
    long_text = "\n".join("предложение " * 60 for _ in range(50))  # > 4096

    pm = AsyncMock()
    qa_session = _make_qa_session()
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
    qa_session = _make_qa_session()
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


async def test_guarded_reset_skips_when_state_changed() -> None:
    # The answer is still delivered (no in-handler tab-switch skip — abandonment
    # is handled by cancelling the runner); but the guarded finally must NOT
    # clobber a state a concurrent /start already moved away from waiting_response.
    pm = AsyncMock()
    qa_session = _make_qa_session()
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=1)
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

    state.set_state.assert_not_awaited()


async def test_html_parse_failure_falls_back_to_plain_and_delivers() -> None:
    from aiogram.exceptions import TelegramBadRequest

    pm = AsyncMock()
    qa_session = _make_qa_session()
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


def test_on_question_locks_and_tracks_before_firing() -> None:
    # Handler contract (source drift-lock): the question's msg_id is tracked
    # (tab-leave cleanup deletes the manager's questions) and the re-entrancy
    # lock (waiting_response) is set BEFORE the runner task is fired — losing
    # either allows orphan messages / two concurrent processes per user.
    src = Path("apps/qa/features/qa_assistant/handlers/handler.py").read_text()
    body = src.split("async def on_question(")[1]
    fire_at = body.index("fire_and_forget_stream(")
    assert body.index("add_msg_id(") < fire_at
    assert body.index("set_state(QASg.waiting_response)") < fire_at


async def test_error_banner_is_tracked_for_tab_leave_cleanup() -> None:
    # Review L7: error banners must join qa_session.msg_ids like answers do —
    # otherwise they survive the tab-leave cleanup and litter the chat.
    pm = AsyncMock()
    qa_session = _make_qa_session()
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=555)
    state = _make_state()

    with patch(_RUN_ONCE, AsyncMock(return_value=("", "overloaded 529"))):
        await on_question_logic(
            telegram_id=42,
            question="Q",
            bot=bot,
            process_manager=pm,
            qa_session=qa_session,
            state=state,
        )

    qa_session.add_msg_id.assert_awaited_with(42, 555)


async def test_post_send_failure_does_not_send_misleading_banner() -> None:
    # Review M4: when the answer ALREADY reached the manager and only the
    # post-send bookkeeping (Redis add_msg_id) blows up, the catch-all must
    # NOT print «could not answer» under a perfectly delivered answer —
    # log the exception, free the lock, send nothing extra.
    pm = AsyncMock()
    qa_session = _make_qa_session()
    qa_session.add_msg_id.side_effect = RuntimeError("redis hiccup")
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=1)
    state = _make_state()

    with patch(_RUN_ONCE, AsyncMock(return_value=("Answer", None))):
        await on_question_logic(
            telegram_id=42,
            question="Q",
            bot=bot,
            process_manager=pm,
            qa_session=qa_session,
            state=state,
        )

    # exactly ONE send — the answer; no fallback banner after it.
    bot.send_message.assert_awaited_once()
    assert "Answer" in bot.send_message.call_args.kwargs["text"]
    state.set_state.assert_awaited_once_with(QASg.waiting_question)
