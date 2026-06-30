from __future__ import annotations

from unittest.mock import AsyncMock

from apps.qa.repositories.redis_qa_session import RedisQASession
from apps.qa.services.qa_tab_service import QATabService
from libs.llm.engine.claude_process_manager import ClaudeProcessManager


async def test_enter_cleans_and_returns_prompt() -> None:
    pm = AsyncMock(spec=ClaudeProcessManager)
    sess = AsyncMock(spec=RedisQASession)
    svc = QATabService(process_manager=pm, qa_session=sess)

    surface = await svc.enter(42)

    # Process-per-question: entry does NOT pre-spawn; it is the catch-all cleanup
    # (cancel stray runner + stop in-flight query + clear stale history).
    pm.stop_background.assert_called_once_with(42)
    sess.clear.assert_awaited_once_with(42)
    # Design §2.3 boundary: tab ENTER deletes the SDK session memory — a
    # refactor back to manual stop+clear would leak one visit's conversation
    # into the next.
    pm.clear_memory.assert_awaited_once_with(42)
    assert "Помощник" in surface.text or "Yordamchi" in surface.text
    # Home surface carries the report button (design §«❓ Home»).
    assert surface.keyboard is not None


async def test_cleanup_stops_and_clears() -> None:
    pm = AsyncMock(spec=ClaudeProcessManager)
    sess = AsyncMock(spec=RedisQASession)
    sess.get_msg_ids.return_value = [10, 20, 30]
    svc = QATabService(process_manager=pm, qa_session=sess)

    msg_ids = await svc.cleanup(42)

    pm.stop_background.assert_called_once_with(42)
    sess.get_msg_ids.assert_awaited_once_with(42)
    sess.clear.assert_awaited_once_with(42)
    # Design §2.3 boundary: tab LEAVE deletes the SDK session memory too.
    pm.clear_memory.assert_awaited_once_with(42)
    assert msg_ids == [10, 20, 30]


async def test_cleanup_empty_msg_ids() -> None:
    pm = AsyncMock(spec=ClaudeProcessManager)
    sess = AsyncMock(spec=RedisQASession)
    sess.get_msg_ids.return_value = []
    svc = QATabService(process_manager=pm, qa_session=sess)

    msg_ids = await svc.cleanup(42)
    assert msg_ids == []


async def test_stop_all() -> None:
    pm = AsyncMock(spec=ClaudeProcessManager)
    sess = AsyncMock(spec=RedisQASession)
    svc = QATabService(process_manager=pm, qa_session=sess)

    await svc.stop_all()
    pm.stop_all.assert_awaited_once()


async def test_satisfies_protocol() -> None:
    from apps.call_bot.services.protocols import QATabHandler

    svc = QATabService(
        process_manager=AsyncMock(spec=ClaudeProcessManager),
        qa_session=AsyncMock(spec=RedisQASession),
    )
    assert isinstance(svc, QATabHandler)
