"""ф5 §4.18-A5: `[[SILENT: <reason>]]` — the fifth marker of the engine family.

A group room is mostly people talking to each other; the brain must be able to
say «I deliberately stay out of this turn» instead of posting filler. A whole
silent reply posts NOTHING and reopens input; a marker mixed with a body
violates «one reply, one type» — the line is dropped and the body delivered.
"""

from __future__ import annotations

from typing import cast
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import structlog.testing
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from hypothesis import given, settings
from hypothesis import strategies as st

from libs.flows.brain_dialog import (
    BrainDialogSG,
    BrainTurnDeps,
    DialogTarget,
    feed_input,
)
from libs.flows.brain_markers import (
    split_silent_line,
)
from libs.llm.engine.claude_runner import drain_pending_streams
from libs.llm.mcp.registry import ToolContext
from libs.models.enums import ManagerRole


def _sent(deps: BrainTurnDeps) -> AsyncMock:
    """`BrainTurnDeps.bot` is typed `Bot`; here it is always an AsyncMock."""
    return cast(AsyncMock, deps.bot.send_message)


@pytest.fixture
def engine_deps() -> BrainTurnDeps:
    return BrainTurnDeps(
        bot=AsyncMock(),
        manager=AsyncMock(),
        state=FSMContext(
            storage=MemoryStorage(),
            key=StorageKey(bot_id=1, chat_id=1, user_id=1),
        ),
        target=DialogTarget(chat_id=1, thread_id=7),
        dialog_key=1,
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


def test_split_silent_line_is_structural() -> None:
    body, reason = split_silent_line("[[SILENT: врач говорит с медсестрой]]")
    assert reason == "врач говорит с медсестрой"
    assert body == ""

    body, reason = split_silent_line("текст с [[SILENT: x]] внутри строки")
    assert reason is None  # whole-line only, like every marker in the family
    assert body == "текст с [[SILENT: x]] внутри строки"

    body, reason = split_silent_line("Ответ врачу.\n[[SILENT: почему-то]]")
    assert reason == "почему-то"
    assert body == "Ответ врачу."


async def test_whole_silent_reply_posts_nothing(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with (
        patch(
            "libs.flows.brain_dialog.run_once",
            AsyncMock(return_value=("[[SILENT: они говорят между собой]]", None)),
        ),
        structlog.testing.capture_logs() as logs,
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()

    _sent(engine_deps).assert_not_awaited()
    assert await engine_deps.state.get_state() == BrainDialogSG.in_dialog.state
    silent = [e for e in logs if e["event"] == "brain_dialog_silent_pass"]
    assert silent and silent[0]["reason"] == "они говорят между собой"


async def test_mixed_marker_and_body_delivers_the_body_with_a_warning(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    reply = "❓ На чём основано решение?\n[[SILENT: передумал]]"
    with (
        patch(
            "libs.flows.brain_dialog.run_once", AsyncMock(return_value=(reply, None))
        ),
        structlog.testing.capture_logs() as logs,
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()

    sent = _sent(engine_deps).call_args_list[-1].kwargs
    # fix-2 ledger 6: the leading ❓ is stripped in code before the send —
    # the icon never reaches a screen on any surface.
    assert sent["text"] == "На чём основано решение?"
    assert "[[SILENT:" not in sent["text"]  # the raw marker never reaches a human
    assert any(e["event"] == "brain_dialog_silent_line_ignored" for e in logs)


async def test_normal_reply_is_unchanged(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # The additive-marker guarantee: a turn with no [[SILENT:]] behaves exactly
    # as before (existing surfaces unaffected).
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("Вердикт: сначала лечение.\n[[CONFIRM]]", None)),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()

    sent = _sent(engine_deps).call_args_list[-1].kwargs
    assert sent["text"] == "Вердикт: сначала лечение."
    data = await engine_deps.state.get_data()
    assert data["confirm_body"] == "Вердикт: сначала лечение."


# ── properties (the marker is engine-wide: lab + producer parse the same line) ──

_MARKER_FREE = st.text(max_size=120).filter(
    lambda t: (
        not any(
            line.strip().startswith("[[SILENT:") and line.strip().endswith("]]")
            for line in t.split("\n")
        )
    )
)


@given(_MARKER_FREE)
@settings(max_examples=200, deadline=None)
def test_text_without_a_whole_marker_line_is_never_touched(body: str) -> None:
    """No false strip: only a WHOLE `[[SILENT: …]]` line is a marker. A reply that
    merely mentions it (or looks close) must come back byte-identical — the other
    brain-dialog surfaces share this parser."""
    assert split_silent_line(body) == (body, None)


# A reason is a single LINE — the marker is whole-line by contract, so a newline
# inside it is not a marker at all and `split_silent_line` leaves it alone.
#
# The split-marker case (a brain emitting `[[SILENT:` and `]]` on two lines) is no
# longer a gap: ф5а's engine-wide `scrub_marker_fragments` runs in the shared turn
# body AFTER the whole-line splits and removes any surviving fragment on ANY
# surface — the property below pins that closure. `split_silent_line` itself stays
# whole-line-only (this filter keeps that property honest about what IT proves).
_REASON = st.text(min_size=1, max_size=40).filter(
    lambda r: "]]" not in r and "\n" not in r
)


@given(_MARKER_FREE, _REASON)
@settings(max_examples=200, deadline=None)
def test_a_whole_marker_line_is_always_stripped_and_never_leaks(
    body: str, reason: str
) -> None:
    """The raw marker must NEVER reach a human, whatever the body around it."""
    rest, parsed = split_silent_line(f"{body}\n[[SILENT: {reason}]]")
    assert "[[SILENT:" not in rest
    assert parsed == (reason.strip() or None)


@given(_MARKER_FREE, st.text(min_size=1, max_size=40).filter(lambda r: "]]" not in r))
@settings(max_examples=200, deadline=None)
def test_a_split_marker_never_reaches_a_human(body: str, reason: str) -> None:
    """ф5а carried finding 1: an UNTERMINATED `[[SILENT:` start (e.g. the reason
    wrapped onto a second line) is scrubbed by the engine-wide pass — the raw
    marker can no longer reach a person on ANY surface."""
    from libs.flows.brain_markers import scrub_marker_fragments

    leaked = f"[[SILENT: {reason}\n...continuation]]\n{body}"
    out = scrub_marker_fragments(leaked, {})
    assert "[[SILENT:" not in out


async def test_the_confirm_route_forwards_silent(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    """fix-2 §4.11 WIRING: the CONFIRMED turn behind the redrawn card reaches
    `run_once` with `route.silent=True` — the flag on `BrainTurnDeps` alone is
    not enough (post-work reviewer finding: only the free-text turn forwarded
    it, and the ⏳ bubble posted under the already-finished card)."""
    import dataclasses

    from libs.flows.brain_dialog import confirm_turn

    deps = dataclasses.replace(engine_deps, silent=True)
    await deps.state.set_state(BrainDialogSG.in_dialog)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("готово", None)),
    ) as run:
        await confirm_turn(
            deps,
            tool_context=ctx,
            outcome_ok=AsyncMock(return_value=True),
            on_success=AsyncMock(),
            log_extra={},
        )
    assert run.await_args is not None
    assert run.await_args.kwargs["route"].silent is True
