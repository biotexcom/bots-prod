"""f9 §4.6 steps 3-4 — `_commit_question_ruling`, the cascade gate.

The gate decides whether a committed decision repaints the question surfaces
❓→🟢/🔴 and releases the sweep hold. Found untested at f9 post-work: the
repeat-entry branch was structurally unreachable (the tool hardcoded
`signals.question_event_id = None`) and no test caught it — these pins make
each branch's reachability a red bar."""

from __future__ import annotations

from unittest.mock import AsyncMock

from apps.doctor.features.dialog.handlers import _commit_question_ruling
from apps.doctor.services.board_service import DoctorBoardService
from libs.llm.mcp.registry import ToolSignals


def _signals(kind: str, answer: str, question_event_id: int | None) -> ToolSignals:
    s = ToolSignals()
    s.decision_kind = kind
    s.decision_answer = answer
    s.question_event_id = question_event_id
    return s


async def test_pre_entry_allow_fires_the_cascade() -> None:
    board = AsyncMock(spec=DoctorBoardService)
    await _commit_question_ruling(_signals("pre_entry", "yes", 42), board, case_id=7)
    board.commit_question_ruling_surface.assert_awaited_once_with(case_id=7, allow=True)


async def test_pre_entry_deny_fires_the_cascade_with_allow_false() -> None:
    board = AsyncMock(spec=DoctorBoardService)
    await _commit_question_ruling(_signals("pre_entry", "no", 42), board, case_id=7)
    board.commit_question_ruling_surface.assert_awaited_once_with(
        case_id=7, allow=False
    )


async def test_repeat_entry_with_an_answered_question_fires_the_cascade() -> None:
    board = AsyncMock(spec=DoctorBoardService)
    await _commit_question_ruling(_signals("repeat_entry", "yes", 42), board, case_id=7)
    board.commit_question_ruling_surface.assert_awaited_once_with(case_id=7, allow=True)


async def test_repeat_entry_without_a_question_stays_quiet() -> None:
    board = AsyncMock(spec=DoctorBoardService)
    await _commit_question_ruling(
        _signals("repeat_entry", "yes", None), board, case_id=7
    )
    board.commit_question_ruling_surface.assert_not_awaited()


async def test_program_switch_never_rides_the_cascade() -> None:
    board = AsyncMock(spec=DoctorBoardService)
    await _commit_question_ruling(
        _signals("program_switch", "yes", 42), board, case_id=7
    )
    board.commit_question_ruling_surface.assert_not_awaited()
