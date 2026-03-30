"""DI provider for DispositionService."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.protocols import ContactDispositionWriter
from call_bot.services.disposition_service import DispositionService
from call_bot.services.protocols import DispositionApplier


class DispositionProvider(Provider):
    """REQUEST scope: DispositionService exposed as concrete + protocol."""

    scope = Scope.REQUEST

    @provide
    def disposition_service(
        self,
        repo: ContactDispositionWriter,
    ) -> AnyOf[DispositionService, DispositionApplier]:
        """Create DispositionService, exposed as both concrete and protocol."""
        return DispositionService(repo=repo)
