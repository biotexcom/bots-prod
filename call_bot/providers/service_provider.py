"""Service DI provider — REQUEST scope resources."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.contact_repo import ContactRepository
from call_bot.services.batch_service import BatchService
from call_bot.services.call_result_service import CallResultService
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import ContactReader, ContactWriter
from supabase import AsyncClient


class ServiceProvider(Provider):
    """REQUEST scope: repository and services."""

    scope = Scope.REQUEST

    @provide
    def get_contact_repo(
        self,
        client: AsyncClient,
    ) -> AnyOf[ContactRepository, ContactReader, ContactWriter]:
        """Create ContactRepository, exposed as all three types."""
        return ContactRepository(client)

    batch_service = provide(BatchService)
    call_result_service = provide(CallResultService)
    import_service = provide(ImportService)
