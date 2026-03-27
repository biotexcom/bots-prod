"""AddGirlProvider — girl creation service."""

from dishka import AnyOf, Provider, Scope, provide

from visa_bot.repositories.protocols import GirlWriter, PassportWriter
from visa_bot.services.add_girl_service import AddGirlService
from visa_bot.services.protocols import GirlCreator


class AddGirlProvider(Provider):
    """Provides AddGirlService (REQUEST scope)."""

    scope = Scope.REQUEST

    @provide
    def add_girl_service(
        self, girls: GirlWriter, passports: PassportWriter
    ) -> AnyOf[AddGirlService, GirlCreator]:
        return AddGirlService(girls=girls, passports=passports)
