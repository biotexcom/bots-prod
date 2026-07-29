"""The producer ✅-press handler's injected services in ONE Dishka key (fix-2 T19).

`on_confirm` already sat at the `handlers.md` §2 five-`FromDishka` cap, and the
instant-✅ path needs a sixth (the crash-net repo). Resolving it from the
container inside the handler is forbidden (DI §5) and would be this file's first
`container.get`, so the deps travel bundled — the same answer `LabConfirmDeps`
gave the lab press.

Auto-discovered by `get_all_providers()` — zero edits elsewhere (DI §6).
"""

from __future__ import annotations

from dataclasses import dataclass

from dishka import Provider, Scope, provide

from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.redis_potential_session import (
    RedisPotentialSession,
)
from apps.potential.repositories.unfinished_confirms_repo import (
    UnfinishedConfirmsRepo,
)
from apps.potential.services.producer_outcome import ProducerOutcomeService
from apps.potential.services.protocols import CardFetcher
from libs.core.config import Settings


@dataclass(frozen=True, slots=True)
class ProducerConfirmDeps:
    """Everything the ✅ press commits with — one key, six services."""

    process_manager: NormalizerProcessManager
    outcome_service: ProducerOutcomeService
    card_fetcher: CardFetcher
    session: RedisPotentialSession
    settings: Settings
    unfinished: UnfinishedConfirmsRepo


class ProducerConfirmDepsProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def confirm_deps(
        self,
        process_manager: NormalizerProcessManager,
        outcome_service: ProducerOutcomeService,
        card_fetcher: CardFetcher,
        session: RedisPotentialSession,
        settings: Settings,
        unfinished: UnfinishedConfirmsRepo,
    ) -> ProducerConfirmDeps:
        return ProducerConfirmDeps(
            process_manager=process_manager,
            outcome_service=outcome_service,
            card_fetcher=card_fetcher,
            session=session,
            settings=settings,
            unfinished=unfinished,
        )
