"""AnalysisServiceProvider -- REQUEST scope, vends 7 narrow Protocols (S5)."""

from __future__ import annotations

from dishka import AnyOf, Provider, Scope, provide

from potential.repositories.protocols import EventBulkWriter, EventWriter
from potential.services.analysis_service import AnalysisService
from potential.services.protocols import (
    AnalysesAppointmentSaver,
    AnalysesNoShowCanceller,
    AnalysesRescheduler,
    AnalysesResultRescheduler,
    AnalysisSubmissionMarker,
    AnalysisVerdictRecorder,
    TreatmentCanceller,
    TreatmentProlonger,
    TreatmentRescheduler,
)


class AnalysisServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def analysis_service(
        self,
        writer: EventWriter,
        bulk: EventBulkWriter,
    ) -> AnyOf[
        AnalysisService,
        AnalysesAppointmentSaver,
        AnalysesRescheduler,
        AnalysesResultRescheduler,
        AnalysisSubmissionMarker,
        AnalysesNoShowCanceller,
        AnalysisVerdictRecorder,
        TreatmentProlonger,
        TreatmentRescheduler,
        TreatmentCanceller,
    ]:
        return AnalysisService(writer=writer, bulk=bulk)
