"""Resolution test for the brain-dialog capture provider (ф2 §4.10). The Pool is
a stand-in (never touched during resolution); the recorder is an APP singleton."""

from __future__ import annotations

from unittest.mock import MagicMock

import asyncpg
import pytest
from dishka import make_async_container

from libs.llm.capture.recorder import DialogRecorder
from libs.providers import get_libs_providers
from libs.providers.dialog_capture import DialogCaptureProvider


@pytest.mark.asyncio
async def test_recorder_resolves_at_app_scope() -> None:
    pool = MagicMock()  # never touched during resolution
    container = make_async_container(
        DialogCaptureProvider(), context={asyncpg.Pool: pool}
    )
    r1 = await container.get(DialogRecorder)
    r2 = await container.get(DialogRecorder)
    assert isinstance(r1, DialogRecorder) and r1 is r2
    await container.close()


def test_registered_in_libs_providers() -> None:
    names = {type(p).__name__ for p in get_libs_providers()}
    assert "DialogCaptureProvider" in names
