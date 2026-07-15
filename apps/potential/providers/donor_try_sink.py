"""DonorTrySinkProvider — the reverse-port adapter behind `DonorTrySink` (ф6 T7).

APP scope (the DoctorSinkProvider precedent): the MCP tool resolves the sink from
the APP parent container, and a pool-only writer at APP scope is the established
pattern. Auto-discovered via `get_all_providers()` — zero edits elsewhere.
"""

from __future__ import annotations

import asyncpg
from dishka import Provider, Scope, provide

from apps.potential.adapters.donor_try_sink import EventDonorTrySink
from apps.potential.services.doctor_dispatch import DoctorDispatchService
from libs.doctor_link import DonorTrySink


class DonorTrySinkProvider(Provider):
    scope = Scope.APP

    @provide
    def donor_try_sink(
        self, pool: asyncpg.Pool, dispatch: DoctorDispatchService
    ) -> DonorTrySink:
        # ф6: inject the dispatch service so a «yes» forwards the donor slice.
        return EventDonorTrySink(pool, dispatch=dispatch)
