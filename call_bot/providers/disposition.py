"""DI provider for DispositionService."""

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.protocols import ContactDispositionWriter
from call_bot.services.disposition_service import DispositionService
from call_bot.services.protocols import DispositionApplier, PipelineRecorder


class DispositionProvider(Provider):
    """REQUEST scope: DispositionService exposed as concrete + protocol."""

    scope = Scope.REQUEST

    @provide
    def disposition_service(
        self,
        repo: ContactDispositionWriter,
        pool: asyncpg.Pool,
        pipeline_entry: PipelineRecorder,
    ) -> AnyOf[DispositionService, DispositionApplier]:
        return DispositionService(repo=repo, pool=pool, pipeline_entry=pipeline_entry)
