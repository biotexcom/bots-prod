"""DifServiceProvider — REQUEST scope, vends Track D Protocols."""

from __future__ import annotations

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.protocols import ContactInProgramWriter
from potential.repositories.candidate_events_repo import CandidateEventsRepository
from potential.services.dif_service import DifService
from potential.services.protocols import (
    DifInjector,
    DifRescheduler,
    DifSkipper,
    FlightRescheduler,
    FlownMarker,
    NotFlownMarker,
)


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
