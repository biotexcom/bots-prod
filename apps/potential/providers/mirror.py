"""MirrorProvider — the instant-repaint fan-out (fix-3 §4.8).

APP scope is forced by its CONSUMERS: the lab and doctor sinks are APP-scoped
(they write from the lab poller, outside any request), and an APP dependency
cannot resolve REQUEST providers.

So THIS file — the composition root, where `container.get` is the sanctioned
tool (DI §5/§6) — opens a request scope per push and hands the service exactly
what it needs. The upshot is a provider whose only dependency is the container
itself: dropping `MirrorProvider()` into any container can never fail its graph,
which matters because a dozen partial test containers assemble the sinks.

Auto-discovered by `get_all_providers()` — zero edits elsewhere (DI §6).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import asyncpg
from aiogram import Bot
from dishka import AsyncContainer, Provider, Scope, provide

from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.mirror import MirrorDeps, MirrorService
from apps.potential.services.protocols import CardFetcher
from libs.core.config import Settings


class MirrorProvider(Provider):
    scope = Scope.APP

    @provide
    def mirror(self, container: AsyncContainer) -> MirrorService:
        @asynccontextmanager
        async def _deps() -> AsyncIterator[MirrorDeps]:
            async with container() as req:
                yield MirrorDeps(
                    pool=await req.get(asyncpg.Pool),
                    bot=await req.get(Bot),
                    session=await req.get(RedisPotentialSession),
                    # The very card fetcher the handlers render from — one card
                    # shape, whoever asks for it.
                    card_fetcher=await req.get(CardFetcher),
                    settings=await req.get(Settings),
                )

        return MirrorService(deps=_deps)
