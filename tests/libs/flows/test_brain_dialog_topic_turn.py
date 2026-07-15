"""ф5а T3: the awaited `run_topic_turn` seam (rebuild-before-send + the four
outcomes) and the engine-wide marker scrubber."""

from __future__ import annotations

from typing import cast
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import structlog.testing
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from libs.flows.brain_dialog import (
    BrainDialogSG,
    BrainTurnDeps,
    DialogTarget,
    run_topic_turn,
    scrub_marker_fragments,
)
from libs.flows.topic_turns import TurnOutcome
from libs.llm.mcp.registry import ToolContext
from libs.models.enums import ManagerRole

_CHAT = -100500
_THREAD = 7


@pytest.fixture
def deps() -> BrainTurnDeps:
    return BrainTurnDeps(
        bot=AsyncMock(),
        manager=AsyncMock(),
        state=FSMContext(
            storage=MemoryStorage(),
            key=StorageKey(bot_id=1, chat_id=_CHAT, user_id=_CHAT, thread_id=_THREAD),
        ),
        target=DialogTarget(chat_id=_CHAT, thread_id=_THREAD),
        dialog_key=99,
        output_language="ru",
    )


@pytest.fixture
def ctx() -> ToolContext:
    return ToolContext(
        telegram_id=1,
        role=ManagerRole.MANAGER,
        bot=AsyncMock(),
        container=MagicMock(),
    )


def _sent(deps: BrainTurnDeps) -> AsyncMock:
    """`BrainTurnDeps.bot` is typed `Bot`; here it is always an AsyncMock."""
    return cast(AsyncMock, deps.bot.send_message)


def _photo(deps: BrainTurnDeps) -> AsyncMock:
    return cast(AsyncMock, deps.bot.send_photo)


async def _pending_true() -> bool:
    return True


async def _pending_false() -> bool:
    return False


def _run_once(reply: str, error: str | None = None) -> AsyncMock:
    return AsyncMock(return_value=(reply, error))


# -- seam outcomes --------------------------------------------------------


async def test_rebuild_discards_the_draft_and_posts_nothing(
    deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    await deps.state.set_state(BrainDialogSG.in_dialog)
    reply = "Отправляю **Анну**\n\n[[TOAST: готово]]\n[[CONFIRM]]"
    with (
        patch("libs.flows.brain_dialog.run_once", _run_once(reply)),
        structlog.testing.capture_logs() as logs,
    ):
        outcome = await run_topic_turn(
            deps,
            prompt="INPUT: x",
            tool_context=ctx,
            log_extra={},
            pending_input=_pending_true,
        )

    assert outcome is TurnOutcome.REBUILD
    _sent(deps).assert_not_called()
    _photo(deps).assert_not_called()
    data = await deps.state.get_data()
    assert "confirm_toast" not in data  # stash untouched on a discarded draft
    assert any(r["event"] == "brain_dialog_turn_rebuilt" for r in logs)


async def test_pending_check_runs_before_confirm_stash(
    deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    await deps.state.set_state(BrainDialogSG.in_dialog)
    reply = "Подтвердите\n\n[[CONFIRM]]"
    with patch("libs.flows.brain_dialog.run_once", _run_once(reply)):
        await run_topic_turn(
            deps,
            prompt="x",
            tool_context=ctx,
            log_extra={},
            pending_input=_pending_true,
        )
    data = await deps.state.get_data()
    assert "confirm_body" not in data


async def test_posted_turn_returns_posted_and_sends(
    deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    await deps.state.set_state(BrainDialogSG.in_dialog)
    _sent(deps).return_value = MagicMock(message_id=101)
    with patch("libs.flows.brain_dialog.run_once", _run_once("❓ Какая программа?")):
        outcome = await run_topic_turn(
            deps,
            prompt="x",
            tool_context=ctx,
            log_extra={},
            pending_input=_pending_false,
        )
    assert outcome is TurnOutcome.POSTED
    _sent(deps).assert_awaited_once()
    data = await deps.state.get_data()
    assert 101 in data["dialog_msg_ids"]
    assert await deps.state.get_state() == BrainDialogSG.in_dialog.state


async def test_silent_pass_returns_silent(
    deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    await deps.state.set_state(BrainDialogSG.in_dialog)
    with patch(
        "libs.flows.brain_dialog.run_once",
        _run_once("[[SILENT: они говорят между собой]]"),
    ):
        outcome = await run_topic_turn(
            deps,
            prompt="x",
            tool_context=ctx,
            log_extra={},
            pending_input=_pending_false,
        )
    assert outcome is TurnOutcome.SILENT
    _sent(deps).assert_not_called()


async def test_error_turn_posts_banner_and_returns_posted(
    deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    await deps.state.set_state(BrainDialogSG.in_dialog)
    with patch("libs.flows.brain_dialog.run_once", _run_once("", error="boom")):
        outcome = await run_topic_turn(
            deps,
            prompt="x",
            tool_context=ctx,
            log_extra={},
            pending_input=_pending_false,
        )
    assert outcome is TurnOutcome.POSTED
    _sent(deps).assert_awaited()  # the banner


async def test_stale_state_discard_returns_dropped(
    deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # No brain state set → the dialog was left (cancel/start race).
    with patch("libs.flows.brain_dialog.run_once", _run_once("любой ответ")):
        outcome = await run_topic_turn(
            deps,
            prompt="x",
            tool_context=ctx,
            log_extra={},
            pending_input=_pending_false,
        )
    assert outcome is TurnOutcome.DROPPED
    _sent(deps).assert_not_called()


async def test_stale_state_discard_clears_the_session_pointer(
    deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    """ф5а post-work (CR1): the finished turn re-wrote the session pointer AFTER
    cancel's clear (cancel_pending never reaches an awaited group turn) — the
    discard branch must clear it again, or the next dialog on this key silently
    resumes the cancelled conversation."""
    with patch("libs.flows.brain_dialog.run_once", _run_once("любой ответ")):
        await run_topic_turn(
            deps,
            prompt="x",
            tool_context=ctx,
            log_extra={},
            pending_input=_pending_false,
        )
    cast(AsyncMock, deps.manager).clear_memory.assert_awaited_once_with(deps.dialog_key)


# -- scrubber -------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "must_absent"),
    [
        ("[[SILENT: reason\n...continuation]]\nтело ответа", "[[SILENT:"),
        ("привет\n[[TOAST: готово]]\nмир", "[[TOAST:"),
        ('[[FACTS: {"name": 1}\nхвост]]\nостаток', "[[FACTS:"),
    ],
)
def test_scrubber_drops_marker_fragments_and_warns(text: str, must_absent: str) -> None:
    with structlog.testing.capture_logs() as logs:
        out = scrub_marker_fragments(text, {})
    assert must_absent not in out
    assert any(r["event"] == "brain_dialog_marker_scrubbed" for r in logs)


def test_scrubber_leaves_clean_text_byte_identical_without_warning() -> None:
    clean = "просто текст\nвторая строка\nтретья"
    with structlog.testing.capture_logs() as logs:
        out = scrub_marker_fragments(clean, {})
    assert out == clean
    assert not any(r["event"] == "brain_dialog_marker_scrubbed" for r in logs)
