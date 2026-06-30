"""PeriodServiceProvider -- REQUEST scope, vends 6 narrow Protocols."""

from __future__ import annotations

from dishka import AnyOf, Provider, Scope, provide

from apps.potential.repositories.protocols import EventBulkWriter, EventWriter
from apps.potential.services.period_service import PeriodService
from apps.potential.services.protocols import (
    CokeExtender,
    CokeFinisher,
    CokeStarter,
    CokeStopper,
    PeriodCanceller,
    PeriodReschedule,
    PeriodWaitingCompleter,
    PeriodWaitingSaver,
)


class PeriodServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def period_service(
        self,
        writer: EventWriter,
        bulk: EventBulkWriter,
    ) -> AnyOf[
        PeriodService,
        PeriodWaitingSaver,
        PeriodWaitingCompleter,
        CokeStarter,
        PeriodReschedule,
        PeriodCanceller,
        CokeFinisher,
        CokeStopper,
        CokeExtender,
    ]:
        return PeriodService(writer=writer, bulk=bulk)
