"""DI for the identity confrontation's answer writes (queue №3).

Its own file, per `dependency-injection.md` §6: a new domain provider is a new
file under `apps/potential/providers/` and `get_all_providers()` picks it up —
zero edits elsewhere.
"""

from __future__ import annotations

import asyncpg
from dishka import Provider, Scope, provide

from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from apps.potential.services.identity_answer_service import IdentityAnswerService


class IdentityAnswerProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def identity_answer_service(self, pool: asyncpg.Pool) -> IdentityAnswerService:
        repo = CandidateEventsRepository(pool)
        # ONE repo satisfies all three narrow ports; the service names them
        # separately so a test can stub just the half it exercises.
        return IdentityAnswerService(writer=repo, bulk=repo, events=repo)
