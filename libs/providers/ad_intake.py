"""Dishka wiring for the shared ad-intake core (APP scope, stateless).

Provided ONCE from libs (E2 / umbrella §3) so multiple channel adapters
(ad_telegram, ad_whatsapp) inject the same IntakeService without a
duplicate-provider error. The Channel is a call-site arg, not a DI singleton.
"""

from __future__ import annotations

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from libs.ad_intake import AdIntakeRepo, AdIntakeRepository, IntakeService


class AdIntakeProvider(Provider):
    @provide(scope=Scope.APP)
    def repo(self, pool: asyncpg.Pool) -> AnyOf[AdIntakeRepository, AdIntakeRepo]:
        return AdIntakeRepository(pool)

    @provide(scope=Scope.APP)
    def intake_service(self, repo: AdIntakeRepo) -> IntakeService:
        return IntakeService(repo)
