"""OtherServiceProvider -- REQUEST scope, vends 4 narrow Protocols (S6 Phase 2)."""

from __future__ import annotations

from dishka import AnyOf, Provider, Scope, provide

from apps.potential.repositories.protocols import EventWriter
from apps.potential.services.other_service import OtherService
from apps.potential.services.protocols import (
    OtherCanceller,
    OtherCompleter,
    OtherRescheduler,
    OtherSaver,
)


class OtherServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def other_service(
        self,
        writer: EventWriter,
    ) -> AnyOf[
        OtherService,
        OtherSaver,
        OtherCompleter,
        OtherRescheduler,
        OtherCanceller,
    ]:
        return OtherService(writer=writer)
