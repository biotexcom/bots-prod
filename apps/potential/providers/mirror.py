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
from dishka.exceptions import NoFactoryError

from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.mirror import MirrorDeps, MirrorService
from apps.potential.services.protocols import CardFetcher, ListPageFetcher
from libs.core.config import Settings
from libs.lab_link import LabDispatcher


async def _optional_lab(req: AsyncContainer) -> LabDispatcher | None:
    """The lab port, or None in a container that has no lab providers."""
    try:
        return await req.get(LabDispatcher)
    except NoFactoryError:
        return None


async def _optional_list(req: AsyncContainer) -> ListPageFetcher | None:
    """The list fetcher, or None in a container without the list provider —
    the LIST screen then skips quietly, exactly as `MirrorDeps` documents.
    (fix-3 Post-work: a bare resolve here killed BOTH mirror halves in any
    partial container, not just the list screen.)"""
    try:
        return await req.get(ListPageFetcher)
    except NoFactoryError:
        return None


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
                    list_fetcher=await _optional_list(req),
                    # Resolved leniently: a unit graph that assembles the sinks
                    # without the lab providers still gets a working manager
                    # half, and the lab half simply stays off there.
                    lab=await _optional_lab(req),
                )

        return MirrorService(deps=_deps)
