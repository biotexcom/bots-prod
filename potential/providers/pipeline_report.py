"""PipelineReportService (APP, pool) + report_potential tool registration."""

from __future__ import annotations

import asyncpg
from dishka import Provider, Scope, provide

import potential.mcp_tools  # noqa: F401 — import triggers register()
from potential.repositories.candidate_events_repo import CandidateEventsRepository
from potential.repositories.report_repo import ReportContactsRepository
from potential.services.pipeline_report_service import PipelineReportService


class PipelineReportProvider(Provider):
    @provide(scope=Scope.APP)
    def report_service(self, pool: asyncpg.Pool) -> PipelineReportService:
        return PipelineReportService(
            report_repo=ReportContactsRepository(pool),
            events_repo=CandidateEventsRepository(pool),
        )
