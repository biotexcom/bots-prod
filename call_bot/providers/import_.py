"""Import DI provider — ImportService."""

from dishka import Provider, Scope, provide

from call_bot.services.import_service import ImportService


class ImportProvider(Provider):
    """REQUEST scope: ImportService."""

    scope = Scope.REQUEST
    import_service = provide(ImportService)
