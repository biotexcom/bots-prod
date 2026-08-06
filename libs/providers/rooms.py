"""Room providers (T24/T25) — the registry, the feed and the roster.

Shared by `apps/lab` today and `apps/doctor` later, so they live in `libs/` and
are listed BY HAND in `get_libs_providers()` (DI §6: libs providers never
auto-register).

All three are REQUEST-scoped: each is a thin reader over the shared `asyncpg.Pool`
with no state of its own, and a request-scoped instance keeps the DI surface
uniform with every other repository in the tree.
"""

from __future__ import annotations

import asyncpg
from dishka import Provider, Scope, provide

from libs.core.config import Settings
from libs.llm.gemini.client import build_gemini_client
from libs.llm.usage import LlmUsageRecorder
from libs.rooms.feed import RoomFeed
from libs.rooms.repo import RoomsRepository
from libs.rooms.roster import RoomRoster
from libs.rooms.translator import GeminiTranslator


class RoomsProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def rooms_repo(self, pool: asyncpg.Pool) -> RoomsRepository:
        return RoomsRepository(pool)

    @provide(scope=Scope.APP)
    def translator(
        self, settings: Settings, recorder: LlmUsageRecorder
    ) -> GeminiTranslator:
        """T34: the mirror's translator, on the FLASH model.

        APP scope like every other Gemini bundle — the client holds an HTTP
        session and the concurrency cap is a module-level semaphore, so one per
        process is both correct and cheapest. Fail-loud on empty Gemini config
        at first resolution (`build_gemini_client`)."""
        return GeminiTranslator(
            client=build_gemini_client(settings),
            model=settings.gemini_flash_model,
            recorder=recorder,
        )

    @provide(scope=Scope.REQUEST)
    def room_feed(self, pool: asyncpg.Pool) -> RoomFeed:
        return RoomFeed(pool)

    @provide(scope=Scope.REQUEST)
    def room_roster(self, pool: asyncpg.Pool) -> RoomRoster:
        return RoomRoster(pool)
