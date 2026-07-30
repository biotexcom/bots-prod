"""LabSinkProvider — the reverse-port adapter behind `CandidateLabSink`.

APP scope is DELIBERATE (plan Task 6, Gemini F1 reconciliation): the
APP-scoped `LabIntakeService` consumes the sink, and an APP dependency cannot
resolve REQUEST providers; a pool-only stateless writer at APP scope is the
established `LabIntakeService`/DI-§15 precedent, not a DI-rule-2 violation.
Auto-discovered via `get_all_providers()` — zero edits elsewhere.
"""

from __future__ import annotations

import asyncpg
from dishka import Provider, Scope, provide

from apps.potential.adapters.lab_sink import EventCandidateLabSink
from apps.potential.services.doctor_dispatch import DoctorDispatchService
from apps.potential.services.mirror import MirrorService
from apps.potential.services.thread_notify import ThreadNotifier
from libs.lab_link import CandidateLabSink


class LabSinkProvider(Provider):
    scope = Scope.APP

    @provide
    def sink(
        self,
        pool: asyncpg.Pool,
        doctor_dispatch: DoctorDispatchService,
        threads: ThreadNotifier,
        mirror: MirrorService,
    ) -> CandidateLabSink:
        # ф4: inject the conveyor dispatch trigger so «собрано» reaches the doctor.
        # Change 17: and the thread notifier, so the lab's answer reaches HER.
        return EventCandidateLabSink(
            pool, doctor_dispatch=doctor_dispatch, threads=threads, mirror=mirror
        )
