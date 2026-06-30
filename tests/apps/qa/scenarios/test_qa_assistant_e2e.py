"""E2E: the QA-assistant tab through the real dispatcher + mock server.

/start → [❓] tab → enter prompt → type a question → process-per-question
answer behind a placeholder + animation → answer delivered → a SECOND
question's prompt is STILL a bare question (memory is the SDK session store,
not a prompt preamble — design §2.1). Error path: a failed stream shows the
⚠️ banner and frees the lock so the next question still gets answered. These
are the chains the unit tests do NOT cover (they call on_question_logic
directly with a patched run_once).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import asyncpg
import pytest

from libs.llm.engine.claude_process_manager import ClaudeProcessManager, StreamEvent
from libs.templates.main_keyboard import TabSwitch
from libs.templates.waiting_phrases import _PHRASES
from tests.mock_server import MockTelegramBot

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

_TID = 70_007
_ANSWER = "Анализы сдаются на 2-3 день цикла."
_WAITING_PHRASES = {phrase for pair in _PHRASES for phrase in pair}


class _FakeClaude:
    """Stand-in `send` stream that records every prompt it was fed."""

    def __init__(self, answer: str = _ANSWER, *, fail: bool = False) -> None:
        self.prompts: list[str] = []
        self._answer = answer
        self._fail = fail

    async def send(
        self, _tid: int, prompt: str, **_kw: Any
    ) -> AsyncIterator[StreamEvent]:
        self.prompts.append(prompt)
        if self._fail:
            yield StreamEvent(kind="error", text="overloaded 529")
        else:
            yield StreamEvent(kind="end", text=self._answer)


async def _enter_qa_tab(e2e_bot: MockTelegramBot) -> None:
    await e2e_bot.send_message("/start")
    await e2e_bot.click_button(TabSwitch(to="qa").pack())


async def test_qa_question_answer_and_memory_chain(
    e2e_bot: MockTelegramBot,
    seeded_trainee: object,
    test_pool: asyncpg.Pool,
) -> None:
    del seeded_trainee, test_pool
    container = e2e_bot.dispatcher["dishka_container"]
    pm = await container.get(ClaudeProcessManager)
    fake = _FakeClaude()
    pm.send = fake.send

    await _enter_qa_tab(e2e_bot)
    bot_texts = [m.text for m in e2e_bot.get_bot_messages() if m.text]
    assert any("Помощник" in t for t in bot_texts), "enter prompt not shown"

    # --- First question → answer delivered, placeholder cleaned up. ---------
    await e2e_bot.send_message("Когда сдавать анализы?")
    bot_texts = [m.text for m in e2e_bot.get_bot_messages() if m.text]
    assert any(_ANSWER in t for t in bot_texts), "answer not delivered"
    assert not (set(bot_texts) & _WAITING_PHRASES), (
        "a waiting-phrase placeholder was left dangling instead of being deleted"
    )
    assert len(fake.prompts) == 1
    assert fake.prompts[0] == "Когда сдавать анализы?"

    # --- Second question → still a bare question: memory is SDK-side --------
    # (design §2.1; the resume/session-store mechanism is unit-locked in
    # tests/libs/llm/engine/test_claude_process_manager.py — at this mocked-
    # manager boundary it is invisible by design).
    await e2e_bot.send_message("А на какой день врач?")
    assert len(fake.prompts) == 2
    assert fake.prompts[1] == "А на какой день врач?"
    assert "ПРЕДЫДУЩИЙ ДИАЛОГ" not in fake.prompts[1]  # no dialogue block


async def test_qa_error_shows_banner_and_frees_lock(
    e2e_bot: MockTelegramBot,
    seeded_trainee: object,
) -> None:
    del seeded_trainee
    container = e2e_bot.dispatcher["dishka_container"]
    pm = await container.get(ClaudeProcessManager)
    failing = _FakeClaude(fail=True)
    pm.send = failing.send

    await _enter_qa_tab(e2e_bot)

    # --- Failed stream → ⚠️ banner, never dead silence. ----------------------
    await e2e_bot.send_message("Вопрос в момент сбоя")
    bot_texts = [m.text for m in e2e_bot.get_bot_messages() if m.text]
    assert any("⚠️" in t for t in bot_texts), "no error banner shown"

    # --- The lock is freed: the next question gets a real answer. -----------
    recovered = _FakeClaude(answer="Ответ после сбоя.")
    pm.send = recovered.send
    await e2e_bot.send_message("Повторный вопрос")
    bot_texts = [m.text for m in e2e_bot.get_bot_messages() if m.text]
    assert any("Ответ после сбоя." in t for t in bot_texts), (
        "lock not freed after error — second question got no answer"
    )
