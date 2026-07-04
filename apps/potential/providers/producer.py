"""ProducerProvider — REQUEST-scoped deps of the brain-conducted producer
(1c): the passport repo + apply service, the identity search, the labs
reader, the C7 outcome service and the MCP-tool registration import. ONE
provider file for the whole producer family — auto-discovered, zero edits
elsewhere."""

from __future__ import annotations

import asyncpg
from dishka import Provider, Scope, provide

import apps.potential.mcp_producer_tools  # noqa: F401 — registration trigger
from apps.potential.repositories.lab_partners_reader import LabPartnersReader
from apps.potential.repositories.passport_repo import PassportRepository
from apps.potential.repositories.protocols import EventReader, ProgramTypeWriter
from apps.potential.services.identity_search import IdentitySearchService
from apps.potential.services.passport_service import PassportApplyService
from apps.potential.services.producer_outcome import ProducerOutcomeService


class ProducerProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def passport_repo(self, pool: asyncpg.Pool) -> PassportRepository:
        return PassportRepository(pool)

    @provide
    def passport_apply_service(
        self, pool: asyncpg.Pool, repo: PassportRepository
    ) -> PassportApplyService:
        return PassportApplyService(pool, repo)

    @provide
    def identity_search(self, pool: asyncpg.Pool) -> IdentitySearchService:
        return IdentitySearchService(pool)

    @provide
    def lab_partners_reader(self, pool: asyncpg.Pool) -> LabPartnersReader:
        return LabPartnersReader(pool)

    @provide
    def producer_outcome(
        self,
        events: EventReader,
        program: ProgramTypeWriter,
        passports: PassportRepository,
    ) -> ProducerOutcomeService:
        return ProducerOutcomeService(
            events=events, program=program, passports=passports
        )
