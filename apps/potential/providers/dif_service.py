"""DifServiceProvider — REQUEST scope, vends Track D Protocols."""

from __future__ import annotations

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from apps.potential.services.dif_service import DifService
from apps.potential.services.protocols import (
    DifInjector,
    DifRescheduler,
    DifSkipper,
    FlightRescheduler,
    FlownMarker,
    NotFlownMarker,
)
from libs.repositories.protocols import ContactInProgramWriter


class DifServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def dif_service(
        self,
        pool: asyncpg.Pool,
        events: CandidateEventsRepository,
        contacts: ContactInProgramWriter,
    ) -> AnyOf[
        DifService,
        DifInjector,
        DifRescheduler,
        DifSkipper,
        FlownMarker,
        NotFlownMarker,
        FlightRescheduler,
    ]:
        return DifService(pool=pool, events=events, contacts=contacts)
