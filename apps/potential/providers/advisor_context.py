"""REQUEST-scoped AdvisorContextBuilder provider (smart-normalizer Part A)."""

from dishka import AnyOf, Provider, Scope, provide

from apps.potential.repositories.passport_repo import PassportRepository
from apps.potential.services.advisor_context import AdvisorContextBuilder
from apps.potential.services.protocols import AdvisorContextSource, CardFetcher


class AdvisorContextProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def advisor_context(
        self, card_fetcher: CardFetcher, passports: PassportRepository
    ) -> AnyOf[AdvisorContextBuilder, AdvisorContextSource]:
        return AdvisorContextBuilder(card_fetcher, passports)
