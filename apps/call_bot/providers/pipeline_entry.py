"""DI provider for PipelineEntryService (auto-discovered)."""

from dishka import AnyOf, Provider, Scope, provide

from apps.call_bot.repositories.protocols import ContactPipelineMarker
from apps.call_bot.services.pipeline_entry import PipelineEntryService
from apps.call_bot.services.protocols import PipelineRecorder
from libs.repositories.protocols import PipelineEntryWriter


class PipelineEntryProvider(Provider):
    """REQUEST scope: PipelineEntryService as concrete + PipelineRecorder."""

    scope = Scope.REQUEST

    @provide
    def pipeline_entry_service(
        self,
        pipeline_writer: PipelineEntryWriter,
        contacts: ContactPipelineMarker,
    ) -> AnyOf[PipelineEntryService, PipelineRecorder]:
        return PipelineEntryService(pipeline_writer=pipeline_writer, contacts=contacts)
