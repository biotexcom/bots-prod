"""`_bootstrap_boards` (item 13) — per-group failure isolation.

The docstring's contract: a misconfigured group NEVER breaks startup, and one
bad group must not skip the rest. This is the only place that guards the whole
`setup()` → `auto_discover` → bot-startup chain from a lab-side Telegram fault.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
import structlog
from aiogram.exceptions import TelegramBadRequest

from apps.lab.config import LabConfig
from apps.lab.features.board import _bootstrap_boards
from libs.topics.topic_service import TopicService
from tests.apps.lab.conftest import one_room

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


def _cfg(lab_id: int, group_id: int) -> LabConfig:
    return LabConfig(lab_id=lab_id, name=f"Lab{lab_id}", rooms=one_room(group_id))


async def test_failing_group_is_isolated_and_the_rest_bootstrap() -> None:
    topics = AsyncMock(spec=TopicService)
    # group 1: the bot lost can_manage_topics (or the chat is not a forum);
    # group 2: healthy.
    topics.bootstrap_board.side_effect = [
        TelegramBadRequest(method=MagicMock(), message="not enough rights"),
        1,
    ]
    container = AsyncMock()
    container.get.side_effect = lambda dep: {TopicService: topics}[dep]
    registry = {1: _cfg(1, -100), 2: _cfg(2, -200)}

    with structlog.testing.capture_logs() as logs:
        await _bootstrap_boards(container, registry)  # must NOT raise

    assert any(e["event"] == "lab_board_bootstrap_failed" for e in logs)
    # the healthy group was still renamed — one bad group skips only itself
    assert any(e["event"] == "lab_board_bootstrapped" for e in logs)
    assert topics.bootstrap_board.await_args.kwargs["group_id"] == -200


async def test_the_bootstrap_posts_nothing_into_the_group() -> None:
    # fix-3 §4.18 (item s): the pinned instruction post is gone — the rename is
    # the whole bootstrap, so a restart adds nothing to the operators' screen.
    topics = AsyncMock(spec=TopicService)
    container = AsyncMock()
    container.get.side_effect = lambda dep: {TopicService: topics}[dep]

    await _bootstrap_boards(container, {1: _cfg(1, -100)})

    container.get.assert_awaited_once_with(TopicService)  # no sender resolved
    topics.bootstrap_board.assert_awaited_once()
