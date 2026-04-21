"""Shared selection test fixtures."""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest
from dishka import Provider, Scope, provide

from libs.telegram.protocols import (
    PotentialTopicEnsurer,
    PotentialTopicHider,
    PotentialTopicRefresher,
)
from selection.repositories.protocols import (
    ContactSelectionReader,
    EventBulkReader,
    EventBulkWriter,
    EventReader,
    EventWriter,
)
from selection.repositories.redis_potential_session import RedisPotentialSession


@dataclass(slots=True)
class SelectionMockHolder:
    """Per-protocol AsyncMocks — test sets return values before act."""

    event_writer: AsyncMock = field(default_factory=AsyncMock)
    event_reader: AsyncMock = field(default_factory=AsyncMock)
    event_bulk_reader: AsyncMock = field(default_factory=AsyncMock)
    event_bulk_writer: AsyncMock = field(default_factory=AsyncMock)
    contact_selection: AsyncMock = field(default_factory=AsyncMock)
    topic_ensurer: AsyncMock = field(default_factory=AsyncMock)
    topic_hider: AsyncMock = field(default_factory=AsyncMock)
    topic_refresher: AsyncMock = field(default_factory=AsyncMock)
    potential_session: AsyncMock = field(default_factory=AsyncMock)


class SelectionTestProvider(Provider):
    """Dishka provider that vends the mocks held by SelectionMockHolder."""

    def __init__(self, holder: SelectionMockHolder) -> None:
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
    def contact_selection(self) -> ContactSelectionReader:
        return self._holder.contact_selection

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


@pytest.fixture
def selection_mocks() -> SelectionMockHolder:
    return SelectionMockHolder()
