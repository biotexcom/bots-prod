"""Shared potential test fixtures."""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest
from dishka import AnyOf, Provider, Scope, provide

from libs.telegram.protocols import (
    PotentialTopicEnsurer,
    PotentialTopicHider,
    PotentialTopicRefresher,
)
from potential.repositories.protocols import (
    ContactPotentialReader,
    EventBulkReader,
    EventBulkWriter,
    EventReader,
    EventWriter,
)
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.analysis_service import AnalysisService
from potential.services.llm_normalizer import GeminiLLMNormalizer
from potential.services.period_service import PeriodService
from potential.services.protocols import (
    AnalysesAppointmentSaver,
    AnalysesNoShowCanceller,
    AnalysesRescheduler,
    AnalysisSubmissionMarker,
    AnalysisVerdictRecorder,
    CokeFinisher,
    CokeStartTransition,
    CokeStopper,
    LLMNormalizer,
    PeriodCanceller,
    PeriodReschedule,
    PeriodWaitingSaver,
    TreatmentCanceller,
    TreatmentProlonger,
)


def _spec_llm_mock() -> AsyncMock:
    # spec=GeminiLLMNormalizer so isinstance(mock, LLMNormalizer) passes via
    # @runtime_checkable Protocol structural check.
    return AsyncMock(spec=GeminiLLMNormalizer)


def _spec_period_service_mock() -> AsyncMock:
    return AsyncMock(spec=PeriodService)


def _spec_analysis_service_mock() -> AsyncMock:
    return AsyncMock(spec=AnalysisService)


@dataclass(slots=True)
class PotentialMockHolder:
    """Per-protocol AsyncMocks — test sets return values before act."""

    event_writer: AsyncMock = field(default_factory=AsyncMock)
    event_reader: AsyncMock = field(default_factory=AsyncMock)
    event_bulk_reader: AsyncMock = field(default_factory=AsyncMock)
    event_bulk_writer: AsyncMock = field(default_factory=AsyncMock)
    contact_potential: AsyncMock = field(default_factory=AsyncMock)
    topic_ensurer: AsyncMock = field(default_factory=AsyncMock)
    topic_hider: AsyncMock = field(default_factory=AsyncMock)
    topic_refresher: AsyncMock = field(default_factory=AsyncMock)
    potential_session: AsyncMock = field(default_factory=AsyncMock)
    llm_normalizer: AsyncMock = field(default_factory=_spec_llm_mock)
    period_service: AsyncMock = field(default_factory=_spec_period_service_mock)
    analysis_service: AsyncMock = field(default_factory=_spec_analysis_service_mock)


class PotentialTestProvider(Provider):
    """Dishka provider that vends the mocks held by PotentialMockHolder."""

    def __init__(self, holder: PotentialMockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide(scope=Scope.REQUEST)
    def events_reader(self) -> EventReader:
        return self._holder.event_reader

    @provide(scope=Scope.REQUEST)
    def events_writer(self) -> EventWriter:
        return self._holder.event_writer

    @provide(scope=Scope.REQUEST)
    def events_bulk_reader(self) -> EventBulkReader:
        return self._holder.event_bulk_reader

    @provide(scope=Scope.REQUEST)
    def events_bulk_writer(self) -> EventBulkWriter:
        return self._holder.event_bulk_writer

    @provide(scope=Scope.REQUEST)
    def contact_potential(self) -> ContactPotentialReader:
        return self._holder.contact_potential

    @provide(scope=Scope.REQUEST)
    def topic_ensurer(self) -> PotentialTopicEnsurer:
        return self._holder.topic_ensurer

    @provide(scope=Scope.REQUEST)
    def topic_hider(self) -> PotentialTopicHider:
        return self._holder.topic_hider

    @provide(scope=Scope.REQUEST)
    def topic_refresher(self) -> PotentialTopicRefresher:
        return self._holder.topic_refresher

    @provide(scope=Scope.APP)
    def session(self) -> RedisPotentialSession:
        return self._holder.potential_session

    @provide(scope=Scope.APP)
    def llm_normalizer(self) -> AnyOf[LLMNormalizer, GeminiLLMNormalizer]:
        return self._holder.llm_normalizer

    @provide(scope=Scope.REQUEST)
    def period_service(
        self,
    ) -> AnyOf[
        PeriodService,
        PeriodWaitingSaver,
        CokeStartTransition,
        PeriodReschedule,
        PeriodCanceller,
        CokeFinisher,
        CokeStopper,
    ]:
        return self._holder.period_service

    @provide(scope=Scope.REQUEST)
    def analysis_service(
        self,
    ) -> AnyOf[
        AnalysisService,
        AnalysesAppointmentSaver,
        AnalysesRescheduler,
        AnalysisSubmissionMarker,
        AnalysesNoShowCanceller,
        AnalysisVerdictRecorder,
        TreatmentProlonger,
        TreatmentCanceller,
    ]:
        return self._holder.analysis_service


@pytest.fixture
def potential_mocks() -> PotentialMockHolder:
    return PotentialMockHolder()
