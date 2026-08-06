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

from libs.rooms.feed import RoomFeed
from libs.rooms.repo import RoomsRepository
from libs.rooms.roster import RoomRoster


class RoomsProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def rooms_repo(self, pool: asyncpg.Pool) -> RoomsRepository:
        return RoomsRepository(pool)

    @provide(scope=Scope.REQUEST)
    def room_feed(self, pool: asyncpg.Pool) -> RoomFeed:
        return RoomFeed(pool)

    @provide(scope=Scope.REQUEST)
    def room_roster(self, pool: asyncpg.Pool) -> RoomRoster:
        return RoomRoster(pool)
