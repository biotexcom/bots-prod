"""DI provider for ManualAddService."""

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from apps.call_bot.repositories.protocols import ContactAdopter, PhoneGuardGateway
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.services.manual_add_service import ManualAddService
from apps.call_bot.services.protocols import ContactCreator, PipelineRecorder
from apps.call_bot.services.take_replace_service import TakeReplaceService
from libs.repositories.protocols import ObzvonGateReader


class ManualAddProvider(Provider):
    """REQUEST scope: the create/adopt use case behind POST /api/webapp/contact."""

    @provide(scope=Scope.REQUEST)
    def manual_add(
        self,
        contacts: ContactAdopter,
        phones: PhoneGuardGateway,
        pool: asyncpg.Pool,
        pipeline_entry: PipelineRecorder,
        gate: ObzvonGateReader,
        call_state: RedisCallState,
        take_replace: TakeReplaceService,
    ) -> AnyOf[ManualAddService, ContactCreator]:
        return ManualAddService(
            contacts=contacts,
            phones=phones,
            pool=pool,
            pipeline_entry=pipeline_entry,
            gate=gate,
            call_state=call_state,
            take_replace=take_replace,
        )
