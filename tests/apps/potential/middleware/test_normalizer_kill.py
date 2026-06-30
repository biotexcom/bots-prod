"""NormalizerKillMiddleware — kill normalizer processes on fls:cancel."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from aiogram.types import CallbackQuery

from apps.potential.middleware.normalizer_kill import NormalizerKillMiddleware
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.llm.engine.claude_process_manager import ClaudeProcessManager


class _ManagerA(ClaudeProcessManager):
    __slots__ = ()


class _ManagerB(ClaudeProcessManager):
    __slots__ = ()


def _make_cb(data: str, tid: int = 42) -> MagicMock:
    # spec=CallbackQuery so the middleware's `isinstance(event, CallbackQuery)`
    # type-narrowing guard passes — production only ever feeds it real
    # CallbackQuery instances (it is attached to callback_query.middleware()).
    cb = MagicMock(spec=CallbackQuery)
    cb.data = data
    cb.from_user = MagicMock(id=tid)
    return cb


async def test_cancel_kills_all_given_manager_types() -> None:
    mgr_a = MagicMock(spec=_ManagerA)
    mgr_b = MagicMock(spec=_ManagerB)
    container = AsyncMock()
    container.get.side_effect = lambda t: {_ManagerA: mgr_a, _ManagerB: mgr_b}[t]
    mw = NormalizerKillMiddleware((_ManagerA, _ManagerB))
    handler = AsyncMock(return_value="handled")
    cb = _make_cb(FlowStepCb(step=FlowStepAction.CANCEL).pack())

    result = await mw(handler, cb, {"dishka_container": container})

    assert result == "handled"
    mgr_a.stop_background.assert_called_once_with(42, reason="cancel")
    mgr_b.stop_background.assert_called_once_with(42, reason="cancel")
    handler.assert_awaited_once()


async def test_cancel_clears_memory_for_every_manager() -> None:
    # Design §2.3 cancel boundary: «[◀ Отмена] at any point» deletes the SDK
    # session memory (transcript + pointer) of every manager type.
    mgr_a = MagicMock(spec=_ManagerA)
    mgr_b = MagicMock(spec=_ManagerB)
    container = AsyncMock()
    container.get.side_effect = lambda t: {_ManagerA: mgr_a, _ManagerB: mgr_b}[t]
    mw = NormalizerKillMiddleware((_ManagerA, _ManagerB))
    cb = _make_cb(FlowStepCb(step=FlowStepAction.CANCEL).pack())

    await mw(AsyncMock(), cb, {"dishka_container": container})

    mgr_a.clear_memory.assert_awaited_once_with(42)
    mgr_b.clear_memory.assert_awaited_once_with(42)


async def test_non_cancel_callback_is_untouched() -> None:
    mgr_a = MagicMock(spec=_ManagerA)
    container = AsyncMock()
    container.get.return_value = mgr_a
    mw = NormalizerKillMiddleware((_ManagerA,))
    handler = AsyncMock(return_value="handled")
    cb = _make_cb(FlowStepCb(step=FlowStepAction.CONFIRM).pack())

    await mw(handler, cb, {"dishka_container": container})

    mgr_a.stop_background.assert_not_called()


async def test_unrelated_prefix_is_untouched() -> None:
    mgr_a = MagicMock(spec=_ManagerA)
    container = AsyncMock()
    container.get.return_value = mgr_a
    mw = NormalizerKillMiddleware((_ManagerA,))
    handler = AsyncMock(return_value="handled")
    cb = _make_cb("other:thing")

    await mw(handler, cb, {"dishka_container": container})

    mgr_a.stop_background.assert_not_called()


async def test_no_container_does_not_crash() -> None:
    mw = NormalizerKillMiddleware((_ManagerA,))
    handler = AsyncMock(return_value="handled")
    cb = _make_cb(FlowStepCb(step=FlowStepAction.CANCEL).pack())

    result = await mw(handler, cb, {})  # no dishka_container

    assert result == "handled"


async def test_redis_failure_in_housekeeping_does_not_kill_cancel() -> None:
    # error-handling.md §5 graceful degradation: clear_memory hitting a Redis
    # blip must NOT swallow the Cancel click — the handler ALWAYS runs;
    # leftover memory expires by TTL / is cleared by the next entry catch-all.
    from redis.exceptions import RedisError

    mgr_a = MagicMock(spec=_ManagerA)
    mgr_a.clear_memory.side_effect = RedisError("redis down")
    container = AsyncMock()
    container.get.return_value = mgr_a
    mw = NormalizerKillMiddleware((_ManagerA,))
    handler = AsyncMock(return_value="handled")
    cb = _make_cb(FlowStepCb(step=FlowStepAction.CANCEL).pack())

    result = await mw(handler, cb, {"dishka_container": container})

    assert result == "handled"
    handler.assert_awaited_once()
