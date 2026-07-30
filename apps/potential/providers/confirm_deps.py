"""The producer ✅-press handler's injected services in ONE Dishka key (fix-2 T19).

`on_confirm` sat at the `handlers.md` §2 five-`FromDishka` cap, so its deps
travel bundled — the same answer `LabConfirmDeps` gave the lab press.

fix-3 §4.6 shrank the bundle from six to four: the press executes STAGED
actions in code, so the outcome seatbelt and the crash-net repo are gone. The
process manager stays — the weekday seatbelt is the one model turn this press
can still take.

Auto-discovered by `get_all_providers()` — zero edits elsewhere (DI §6).
"""

from __future__ import annotations

from dataclasses import dataclass

from dishka import Provider, Scope, provide

from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.redis_potential_session import (
    RedisPotentialSession,
)
from apps.potential.services.protocols import CardFetcher
from libs.core.config import Settings


@dataclass(frozen=True, slots=True)
class ProducerConfirmDeps:
    """Everything the ✅ press commits with — one key, six services."""

    process_manager: NormalizerProcessManager
    card_fetcher: CardFetcher
    session: RedisPotentialSession
    settings: Settings


class ProducerConfirmDepsProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def confirm_deps(
        self,
        process_manager: NormalizerProcessManager,
        card_fetcher: CardFetcher,
        session: RedisPotentialSession,
        settings: Settings,
    ) -> ProducerConfirmDeps:
        return ProducerConfirmDeps(
            process_manager=process_manager,
            card_fetcher=card_fetcher,
            session=session,
            settings=settings,
        )
