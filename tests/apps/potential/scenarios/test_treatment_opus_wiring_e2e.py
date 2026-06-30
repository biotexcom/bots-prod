"""E2E DI-wiring: treatment normalizer resolves to a distinct Opus manager mock."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from apps.potential.providers.normalizer import (
    NormalizerProcessManager,
    TreatmentNormalizerProcessManager,
)
from tests.mock_server import MockTelegramBot

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]


async def test_treatment_and_plain_managers_resolve_distinctly(
    e2e_bot: MockTelegramBot,
) -> None:
    container = e2e_bot.dispatcher["dishka_container"]
    plain = await container.get(NormalizerProcessManager)
    treatment = await container.get(TreatmentNormalizerProcessManager)
    assert plain is not treatment
    assert isinstance(treatment, AsyncMock)
