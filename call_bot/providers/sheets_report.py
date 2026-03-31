"""DI provider for SheetsReportService."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.services.protocols import DispositionReporter
from call_bot.services.sheets_report_service import SheetsReportService
from libs.config import Settings
from libs.google_sheets import GoogleSheetsClient
from libs.repositories.protocols import ManagerAuthChecker, ManagerSpreadsheetWriter


class SheetsReportProvider(Provider):
    """REQUEST scope: SheetsReportService → DispositionReporter."""

    scope = Scope.REQUEST

    @provide
    def sheets_reporter(
        self,
        sheets: GoogleSheetsClient,
        manager_reader: ManagerAuthChecker,
        manager_writer: ManagerSpreadsheetWriter,
        settings: Settings,
    ) -> AnyOf[SheetsReportService, DispositionReporter]:
        return SheetsReportService(
            sheets=sheets,
            manager_reader=manager_reader,
            manager_writer=manager_writer,
            settings=settings,
        )
