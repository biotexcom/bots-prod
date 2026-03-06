"""Tests for call_bot.app.dispatcher — create_dispatcher()."""

from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.strategy import FSMStrategy

from call_bot.app import create_dispatcher


class TestCreateDispatcher:
    def test_returns_dispatcher(self) -> None:
        dp = create_dispatcher(MemoryStorage())
        assert isinstance(dp, Dispatcher)

    def test_uses_provided_storage(self) -> None:
        storage = MemoryStorage()
        dp = create_dispatcher(storage)
        assert dp.storage is storage

    def test_fsm_strategy_user_in_topic(self) -> None:
        dp = create_dispatcher(MemoryStorage())
        assert dp.fsm.strategy == FSMStrategy.USER_IN_TOPIC

    def test_includes_trainee_router(self) -> None:
        dp = create_dispatcher(MemoryStorage())
        router_names = [r.name for r in dp.chain_tail]
        assert "trainee" in router_names

    def test_includes_topic_router(self) -> None:
        dp = create_dispatcher(MemoryStorage())
        router_names = [r.name for r in dp.chain_tail]
        assert "topic" in router_names

    def test_has_outer_middleware(self) -> None:
        dp = create_dispatcher(MemoryStorage())
        assert len(dp.update.outer_middleware) >= 2
