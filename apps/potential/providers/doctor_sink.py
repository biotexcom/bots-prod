"""DoctorSinkProvider — the reverse-port adapter behind `CandidateDoctorSink`.

APP scope is DELIBERATE (the LabSinkProvider precedent): the MCP tool resolves
the sink from the APP parent container (the MCP1 lesson — tools never see a
REQUEST container), and a pool-only stateless writer at APP scope is the
established pattern. Auto-discovered via `get_all_providers()` — zero edits
elsewhere.
"""

from __future__ import annotations

import asyncpg
from dishka import Provider, Scope, provide

from apps.potential.adapters.doctor_sink import EventCandidateDoctorSink
from apps.potential.services.doctor_dispatch import DoctorDispatchService
from apps.potential.services.mirror import MirrorService
from apps.potential.services.thread_notify import ThreadNotifier
from libs.doctor_link import CandidateDoctorSink


class DoctorSinkProvider(Provider):
    scope = Scope.APP

    @provide
    def doctor_sink(
        self,
        pool: asyncpg.Pool,
        dispatch: DoctorDispatchService,
        threads: ThreadNotifier,
        mirror: MirrorService,
    ) -> CandidateDoctorSink:
        # ф6: inject the dispatch service so a committed verdict forwards the
        # donor slice to doctor 2 (supervised f&f). Change 17: and the thread
        # notifier, so his words land under her card instead of nowhere.
        return EventCandidateDoctorSink(
            pool, dispatch=dispatch, threads=threads, mirror=mirror
        )
