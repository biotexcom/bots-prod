"""CallbackServiceProvider -- REQUEST scope, vends QueueReturner Protocol (S6.9)."""

from __future__ import annotations

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.protocols import ContactReturnToQueueWriter
from potential.repositories.protocols import EventReader
from potential.services.callback_service import ReturnToQueueService
from potential.services.protocols import QueueReturner


class CallbackServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def callback_service(
        self,
        pool: asyncpg.Pool,
        events: EventReader,
        contacts: ContactReturnToQueueWriter,
    ) -> AnyOf[ReturnToQueueService, QueueReturner]:
        return ReturnToQueueService(
            pool=pool,
            events=events,
            contacts=contacts,
        )
