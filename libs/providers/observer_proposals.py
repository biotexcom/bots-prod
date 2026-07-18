"""DI for the observer-proposals fate repo (f7 §4.8). APP scope: one repo over
the shared Pool; `brain_version` is computed ONCE at boot (Clarify 7)."""

from __future__ import annotations

from collections.abc import AsyncIterator

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from libs.core.config import REPO_ROOT
from libs.flows.observer_proposals import (
    ObserverProposalsRepo,
    ProposalPressSide,
    ProposalRaiseSide,
    ProposalStateReader,
    ProposalSweepSide,
    brain_version_at_boot,
)


class ObserverProposalsProvider(Provider):
    scope = Scope.APP

    @provide
    async def repo(
        self, pool: asyncpg.Pool
    ) -> AsyncIterator[
        AnyOf[
            ObserverProposalsRepo,
            ProposalRaiseSide,
            ProposalPressSide,
            ProposalStateReader,
            ProposalSweepSide,
        ]
    ]:
        # DI §14: ONE repo behind every slice key — handlers inject only the
        # narrow surface they use (raise / press / state / sweep).
        yield ObserverProposalsRepo(
            pool, brain_version=brain_version_at_boot(REPO_ROOT)
        )
