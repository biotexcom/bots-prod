"""Import DI provider — ImportService."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.protocols import ContactBulkWriter, ContactPhoneChecker
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import CsvImporter


class ImportProvider(Provider):
    """REQUEST scope: ImportService exposed as concrete + protocol."""

    scope = Scope.REQUEST

    @provide
    def import_service(
        self,
        reader: ContactPhoneChecker,
        writer: ContactBulkWriter,
    ) -> AnyOf[ImportService, CsvImporter]:
        """Create ImportService, exposed as both concrete and protocol."""
        return ImportService(reader, writer)
