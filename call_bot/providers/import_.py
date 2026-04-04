"""Import DI provider — ImportService."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.protocols import (
    ContactBulkWriter,
    ContactPhoneBulkWriter,
    ContactPhoneChecker,
)
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import CsvImporter


class ImportProvider(Provider):
    """REQUEST scope: ImportService exposed as concrete + protocol."""

    scope = Scope.REQUEST

    @provide
    def import_service(
        self,
        phone_checker: ContactPhoneChecker,
        writer: ContactBulkWriter,
        phone_writer: ContactPhoneBulkWriter,
    ) -> AnyOf[ImportService, CsvImporter]:
        """Create ImportService, exposed as both concrete and protocol."""
        return ImportService(phone_checker, writer, phone_writer)
