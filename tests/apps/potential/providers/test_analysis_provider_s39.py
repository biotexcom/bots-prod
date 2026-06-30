"""Phase S39 — verify AnalysisService satisfies new Protocol contracts."""

from __future__ import annotations

from unittest.mock import AsyncMock

from apps.potential.services.analysis_service import AnalysisService
from apps.potential.services.protocols import (
    Doctor1stScheduler,
    Doctor2ndScheduler,
    GlobalStopExecutor,
)


def _make_svc() -> AnalysisService:
    return AnalysisService(
        writer=AsyncMock(),
        bulk=AsyncMock(),
        program_type_writer=AsyncMock(),
    )


def test_analysis_service_is_doctor_1st_scheduler() -> None:
    assert isinstance(_make_svc(), Doctor1stScheduler)


def test_analysis_service_is_doctor_2nd_scheduler() -> None:
    assert isinstance(_make_svc(), Doctor2ndScheduler)


def test_analysis_service_is_global_stop_executor() -> None:
    assert isinstance(_make_svc(), GlobalStopExecutor)
