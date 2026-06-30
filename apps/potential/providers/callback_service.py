"""CallbackServiceProvider -- REQUEST scope, vends QueueReturner Protocol (S6.9)."""

from __future__ import annotations

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from apps.potential.repositories.protocols import EventReader
from apps.potential.services.callback_service import ReturnToQueueService
from apps.potential.services.protocols import QueueReturner
from libs.repositories.protocols import ContactReturnToQueueWriter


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
