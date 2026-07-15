"""ф5а T4 (grill №6): the 12 h doctor-topic sweep clears the doctor's session
memory for the swept case — the doctor holds resumable memory now (D6), so a
swept topic must not leave a stale interrogation behind."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import structlog.testing

from apps.doctor.config import DoctorRegistry
from apps.doctor.providers.operator import DoctorOperatorProcessManager
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.services.board_service import DoctorBoardService
from libs.topics.topic_service import OverdueTopic, TopicService
from scheduled_jobs import _run_doctor_topic_sweep_once

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]


class _FakeRequest:
    def __init__(self, mapping: dict[type, Any]) -> None:
        self._m = mapping

    async def get(self, t: type) -> Any:
        return self._m[t]


class _FakeContainer:
    def __init__(self, mapping: dict[type, Any]) -> None:
        self._m = mapping

    def __call__(self) -> _FakeContainer:
        return self

    async def __aenter__(self) -> _FakeRequest:
        return _FakeRequest(self._m)

    async def __aexit__(self, *_a: object) -> bool:
        return False


async def test_doctor_sweep_clears_session_memory_for_the_swept_case() -> None:
    manager = AsyncMock(spec=DoctorOperatorProcessManager)
    manager.stop_background = MagicMock()  # stop_background is sync
    board = AsyncMock(spec=DoctorBoardService)
    case_repo = AsyncMock(spec=DoctorCaseRepository)
    registry = MagicMock(spec=DoctorRegistry)
    topics = AsyncMock(spec=TopicService)

    async def fake_sweep(_source: Any, *, now: Any, on_deleted: Any) -> int:
        await on_deleted(
            OverdueTopic(
                group_id=-100500, thread_id=7, key="case:11", is_deletable=True
            )
        )
        return 1

    topics.sweep.side_effect = fake_sweep

    container = _FakeContainer(
        {
            TopicService: topics,
            DoctorBoardService: board,
            DoctorCaseRepository: case_repo,
            DoctorRegistry: registry,
            DoctorOperatorProcessManager: manager,
        }
    )
    app = MagicMock()
    app.state.dishka_container = container

    with structlog.testing.capture_logs() as logs:
        await _run_doctor_topic_sweep_once(app)

    manager.stop_background.assert_called_once_with(11)
    manager.clear_memory.assert_awaited_once_with(11)
    case_repo.mark_topic_swept.assert_awaited_once_with(11)
    assert any(r["event"] == "doctor_topic_swept_memory_cleared" for r in logs)
