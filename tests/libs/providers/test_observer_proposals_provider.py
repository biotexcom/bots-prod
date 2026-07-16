"""Resolution test for the observer-proposals provider (f7 §4.8). The Pool is a
stand-in (never touched during resolution); the repo is an APP singleton."""

from __future__ import annotations

from unittest.mock import MagicMock

import asyncpg
import pytest
from dishka import make_async_container

from libs.flows.observer_proposals import ObserverProposalsRepo
from libs.providers import get_libs_providers
from libs.providers.observer_proposals import ObserverProposalsProvider


@pytest.mark.asyncio
async def test_repo_resolves_at_app_scope() -> None:
    pool = MagicMock()  # never touched during resolution
    container = make_async_container(
        ObserverProposalsProvider(), context={asyncpg.Pool: pool}
    )
    r1 = await container.get(ObserverProposalsRepo)
    r2 = await container.get(ObserverProposalsRepo)
    assert isinstance(r1, ObserverProposalsRepo) and r1 is r2
    await container.close()


def test_registered_in_libs_providers() -> None:
    names = {type(p).__name__ for p in get_libs_providers()}
    assert "ObserverProposalsProvider" in names
