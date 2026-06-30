"""FinaleServiceProvider — REQUEST scope, vends ProgramJoinedMarker."""

from __future__ import annotations

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from apps.potential.services.finale_service import FinaleService
from apps.potential.services.protocols import ProgramJoinedMarker
from libs.repositories.protocols import ContactInProgramWriter


class FinaleServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def finale_service(
        self,
        pool: asyncpg.Pool,
        events: CandidateEventsRepository,
        contacts: ContactInProgramWriter,
    ) -> AnyOf[FinaleService, ProgramJoinedMarker]:
        return FinaleService(
            pool=pool,
            events=events,
            contacts=contacts,
        )
