"""DoctorDispatchProvider — the potential-side conveyor trigger service.

APP scope: the sink (also APP-scoped) fires it as supervised f&f, and it drives
the doctor conduit outside any Telegram update. Auto-discovered via
`get_all_providers()`. Depends on the DoctorDispatcher port (doctor providers)."""

from __future__ import annotations

import asyncpg
from dishka import Provider, Scope, provide

from apps.potential.services.doctor_dispatch import DoctorDispatchService
from libs.doctor_link import DoctorDispatcher


class DoctorDispatchProvider(Provider):
    """Provides the DoctorDispatchService (the ANALYSES_COLLECTED trigger)."""

    @provide(scope=Scope.APP)
    def service(
        self, pool: asyncpg.Pool, dispatcher: DoctorDispatcher
    ) -> DoctorDispatchService:
        return DoctorDispatchService(pool, dispatcher)
