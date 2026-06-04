"""The libs AdIntakeProvider resolves IntakeService + AdIntakeRepo (APP scope)."""

from __future__ import annotations

from unittest.mock import MagicMock

import asyncpg
import pytest
from dishka import Provider, Scope, make_async_container, provide

from libs.ad_intake import AdIntakeRepo, IntakeService
from libs.providers.ad_intake import AdIntakeProvider


class _PoolStub(Provider):
    scope = Scope.APP

    @provide
    def pool(self) -> asyncpg.Pool:
        return MagicMock(spec=asyncpg.Pool)


@pytest.mark.asyncio
async def test_resolves_service_and_repo() -> None:
    container = make_async_container(_PoolStub(), AdIntakeProvider())
    try:
        assert isinstance(await container.get(IntakeService), IntakeService)
        assert isinstance(await container.get(AdIntakeRepo), AdIntakeRepo)
    finally:
        await container.close()
