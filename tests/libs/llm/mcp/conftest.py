from __future__ import annotations

from collections.abc import Callable
from unittest.mock import MagicMock

import pytest

from libs.llm.mcp.registry import ToolContext
from libs.models.enums import ManagerRole, Surface


@pytest.fixture
def make_tool_context() -> Callable[..., ToolContext]:
    """Factory for a `ToolContext` with mocked bot + container. Accepts
    `role=`, `surface=` and `file_kind=` overrides; the container is a MagicMock
    so a test can set `.get = AsyncMock(...)` to stub Dishka resolution."""

    def _make(
        *,
        role: ManagerRole = ManagerRole.OWNER,
        surface: Surface | None = None,
        telegram_id: int = 1,
        file_id: str | None = None,
        file_kind: str | None = None,
    ) -> ToolContext:
        return ToolContext(
            telegram_id=telegram_id,
            role=role,
            bot=MagicMock(),
            container=MagicMock(),
            surface=surface,
            file_id=file_id,
            file_kind=file_kind,
        )

    return _make
