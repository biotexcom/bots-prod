"""Tests for active poller registry."""

import asyncio
import contextlib
import time
from collections.abc import Generator

import pytest

from call_bot.common.active_pollers import (
    cancel_poller,
    get_active_pollers,
    poller_done_callback,
    register_poller,
    unregister_poller,
)


@pytest.fixture(autouse=True)
def _clean_registry() -> Generator[None]:
    """Clear registry before and after each test."""
    get_active_pollers().clear()
    yield
    for info in get_active_pollers().values():
        info.task.cancel()
    get_active_pollers().clear()


async def _noop() -> None:
    await asyncio.sleep(3600)


class TestRegisterPoller:
    async def test_registers_new_poller(self) -> None:
        task = asyncio.create_task(_noop())
        now = time.monotonic()
        register_poller(
            contact_id=42,
            task=task,
            phone="+998901234567",
            telegram_id=111,
            started_at=now,
        )
        pollers = get_active_pollers()
        assert 42 in pollers
        info = pollers[42]
        assert info.task is task
        assert info.phone == "+998901234567"
        assert info.telegram_id == 111
        assert info.started_at == now
        task.cancel()

    async def test_overwrites_existing(self) -> None:
        task1 = asyncio.create_task(_noop())
        task2 = asyncio.create_task(_noop())
        register_poller(
            contact_id=1,
            task=task1,
            phone="+1",
            telegram_id=1,
            started_at=0,
        )
        register_poller(
            contact_id=1,
            task=task2,
            phone="+2",
            telegram_id=2,
            started_at=1,
        )
        assert get_active_pollers()[1].task is task2
        task1.cancel()
        task2.cancel()


class TestUnregisterPoller:
    async def test_removes_poller(self) -> None:
        task = asyncio.create_task(_noop())
        register_poller(
            contact_id=5,
            task=task,
            phone="+5",
            telegram_id=5,
            started_at=0,
        )
        unregister_poller(5)
        assert 5 not in get_active_pollers()
        task.cancel()

    def test_noop_for_missing_id(self) -> None:
        unregister_poller(999)  # no error


class TestCancelPoller:
    async def test_cancels_and_removes(self) -> None:
        task = asyncio.create_task(_noop())
        register_poller(
            contact_id=7,
            task=task,
            phone="+7",
            telegram_id=7,
            started_at=0,
        )
        result = cancel_poller(7)
        assert result is True
        assert 7 not in get_active_pollers()
        with pytest.raises(asyncio.CancelledError):
            await task

    def test_returns_false_for_missing(self) -> None:
        assert cancel_poller(999) is False

    async def test_returns_false_for_already_done(self) -> None:
        task = asyncio.create_task(asyncio.sleep(0))
        await task
        register_poller(
            contact_id=8,
            task=task,
            phone="+8",
            telegram_id=8,
            started_at=0,
        )
        assert cancel_poller(8) is False

    async def test_done_task_removed_from_registry(self) -> None:
        """cancel_poller removes done task from registry even if not cancelled."""
        task = asyncio.create_task(asyncio.sleep(0))
        await task
        register_poller(
            contact_id=9,
            task=task,
            phone="+9",
            telegram_id=9,
            started_at=0,
        )
        cancel_poller(9)
        assert 9 not in get_active_pollers()


class TestPollerDoneCallback:
    async def test_removes_correct_task(self) -> None:
        """Callback removes only the matching task, not others."""
        t1 = asyncio.create_task(_noop())
        t2 = asyncio.create_task(_noop())
        register_poller(
            contact_id=10,
            task=t1,
            phone="+10",
            telegram_id=10,
            started_at=0,
        )
        register_poller(
            contact_id=20,
            task=t2,
            phone="+20",
            telegram_id=20,
            started_at=0,
        )
        t1.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await t1
        poller_done_callback(t1)
        assert 10 not in get_active_pollers()
        assert 20 in get_active_pollers()
        t2.cancel()

    async def test_noop_for_unknown_task(self) -> None:
        """Callback doesn't crash for task not in registry."""
        task = asyncio.create_task(asyncio.sleep(0))
        await task
        poller_done_callback(task)  # no error


class TestGetActivePollers:
    def test_empty_initially(self) -> None:
        assert get_active_pollers() == {}

    async def test_returns_all_registered(self) -> None:
        t1 = asyncio.create_task(_noop())
        t2 = asyncio.create_task(_noop())
        register_poller(
            contact_id=1,
            task=t1,
            phone="+1",
            telegram_id=1,
            started_at=0,
        )
        register_poller(
            contact_id=2,
            task=t2,
            phone="+2",
            telegram_id=2,
            started_at=1,
        )
        assert len(get_active_pollers()) == 2
        t1.cancel()
        t2.cancel()
