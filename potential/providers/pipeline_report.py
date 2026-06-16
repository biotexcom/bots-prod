"""PipelineReportService (APP, pool) + report_potential tool registration."""

from __future__ import annotations

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

import potential.mcp_tools  # noqa: F401 — import triggers register()
from libs.services.report_builder import ReportFileBuilder
from potential.repositories.candidate_events_repo import CandidateEventsRepository
from potential.repositories.report_repo import ReportContactsRepository
from potential.services.pipeline_report_service import PipelineReportService


class PipelineReportProvider(Provider):
    @provide(scope=Scope.APP)
    def report_service(
        self, pool: asyncpg.Pool
    ) -> AnyOf[PipelineReportService, ReportFileBuilder]:
        # AnyOf: potential injects the concrete service; the qa surface injects
        # only the libs `ReportFileBuilder` slice (no qa->potential import).
        return PipelineReportService(
            report_repo=ReportContactsRepository(pool),
            events_repo=CandidateEventsRepository(pool),
        )
