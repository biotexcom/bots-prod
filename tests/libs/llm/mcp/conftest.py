from __future__ import annotations

from collections.abc import Callable
from unittest.mock import AsyncMock, MagicMock

import pytest

from libs.llm.mcp.registry import ToolContext
from libs.models.enums import ManagerRole, Surface


def tool_container_get(
    *, service: object, prefetcher: object | None = None
) -> AsyncMock:
    """A `container.get` that answers per requested TYPE.

    On the manager surface `read_file` resolves TWO keys — the reader and the
    capture-time `VisionPrefetchService` (vision-speed T9) — so a
    single-return AsyncMock would hand the tool a prefetcher when it asked for
    the reader. The default prefetcher claims NOTHING, i.e. the tool reads live,
    which is the behaviour every pre-T9 test was written against.
    """
    from libs.vision.prefetch import VisionPrefetchService

    if prefetcher is None:
        prefetcher = AsyncMock(spec=VisionPrefetchService)
        prefetcher.claim.return_value = None

    async def _get(key: type) -> object:
        return prefetcher if key is VisionPrefetchService else service

    return AsyncMock(side_effect=_get)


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
        contact_id: int | None = None,
    ) -> ToolContext:
        return ToolContext(
            telegram_id=telegram_id,
            role=role,
            bot=MagicMock(),
            container=MagicMock(),
            surface=surface,
            file_id=file_id,
            file_kind=file_kind,
            contact_id=contact_id,
        )

    return _make
