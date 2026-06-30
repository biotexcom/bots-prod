"""REQUEST-scoped TraineeCardService provider."""

from dishka import AnyOf, Provider, Scope, provide

from apps.potential.repositories.protocols import EventReader
from apps.potential.services.card_service import TraineeCardService
from apps.potential.services.protocols import CardFetcher
from libs.repositories.protocols import ContactByIdReader, ContactPhoneReader


class CardServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def service(
        self,
        contacts: ContactByIdReader,
        phones: ContactPhoneReader,
        events: EventReader,
    ) -> AnyOf[TraineeCardService, CardFetcher]:
        return TraineeCardService(
            contacts=contacts,
            phones=phones,
            events=events,
        )
