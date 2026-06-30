"""DI provider for DispositionService."""

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from apps.call_bot.repositories.protocols import ContactDispositionWriter
from apps.call_bot.services.disposition_service import DispositionService
from apps.call_bot.services.protocols import DispositionApplier, PipelineRecorder
from libs.repositories.protocols import ObzvonGateReader


class DispositionProvider(Provider):
    """REQUEST scope: DispositionService exposed as concrete + protocol."""

    scope = Scope.REQUEST

    @provide
    def disposition_service(
        self,
        repo: ContactDispositionWriter,
        pool: asyncpg.Pool,
        pipeline_entry: PipelineRecorder,
        gate: ObzvonGateReader,
    ) -> AnyOf[DispositionService, DispositionApplier]:
        return DispositionService(
            repo=repo, pool=pool, pipeline_entry=pipeline_entry, gate=gate
        )
