"""AnalysisServiceProvider -- REQUEST scope, vends narrow Protocols."""

from __future__ import annotations

from dishka import AnyOf, Provider, Scope, provide

from apps.potential.repositories.protocols import (
    EventBulkWriter,
    EventWriter,
    ProgramTypeWriter,
)
from apps.potential.services.analysis_service import AnalysisService
from apps.potential.services.protocols import (
    AnalysesAppointmentSaver,
    AnalysesNoShowCanceller,
    AnalysesRescheduler,
    AnalysesResultRescheduler,
    AnalysisSubmissionMarker,
    AnalysisVerdictRecorder,
    Doctor1stScheduler,
    Doctor2ndScheduler,
    DoctorRescheduler,
    DonorVerdictRecorder,
    GlobalStopExecutor,
    ProgramTypeSetter,
    TreatmentCanceller,
    TreatmentCompleter,
    TreatmentProlonger,
    TreatmentRescheduler,
)


class AnalysisServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def analysis_service(
        self,
        writer: EventWriter,
        bulk: EventBulkWriter,
        program_type_writer: ProgramTypeWriter,
    ) -> AnyOf[
        AnalysisService,
        AnalysesAppointmentSaver,
        AnalysesRescheduler,
        AnalysesResultRescheduler,
        AnalysisSubmissionMarker,
        AnalysesNoShowCanceller,
        AnalysisVerdictRecorder,
        TreatmentCompleter,
        TreatmentProlonger,
        TreatmentRescheduler,
        TreatmentCanceller,
        Doctor1stScheduler,
        Doctor2ndScheduler,
        DoctorRescheduler,
        DonorVerdictRecorder,
        GlobalStopExecutor,
        ProgramTypeSetter,
    ]:
        return AnalysisService(
            writer=writer,
            bulk=bulk,
            program_type_writer=program_type_writer,
        )
