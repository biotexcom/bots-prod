"""Shared fixtures for libs.flows tests (S4b: FSM-only contract)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import timedelta
from unittest.mock import AsyncMock

import pytest
from aiogram import Dispatcher
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.base import DefaultKeyBuilder
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.fsm.strategy import FSMStrategy
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from potential.models.llm import NormalizedResult
from potential.services.llm_normalizer import GeminiLLMNormalizer


class FlowStates(StatesGroup):
    waiting_input = State()
    waiting_confirm = State()
    waiting_manual = State()
    waiting_manual_confirm = State()


@pytest.fixture
def llm() -> AsyncMock:
    # spec=GeminiLLMNormalizer so isinstance(mock, LLMNormalizer) passes via
    # @runtime_checkable Protocol structural check.
    mock = AsyncMock(spec=GeminiLLMNormalizer)
    canned = NormalizedResult(
        short_ru="испр. текст",
        short_uz="tuzat. matn",
        full_ru="исправленный текст",
        full_uz="tuzatilgan matn",
        original_lang="ru",
        normalized_by_llm=True,
    )
    mock.normalize_bilingual.return_value = canned
    mock.normalize_short.return_value = canned
    return mock


@pytest.fixture
def flow_states() -> type[FlowStates]:
    return FlowStates


@pytest.fixture
def dp() -> Dispatcher:
    # MemoryStorage -- fast path for all non-restart tests.
    storage = MemoryStorage()
    return Dispatcher(storage=storage, fsm_strategy=FSMStrategy.USER_IN_TOPIC)


@pytest.fixture
def fake_redis_server() -> FakeServer:
    return FakeServer()


def make_redis_storage(server: FakeServer) -> RedisStorage:
    """Build a RedisStorage against a shared FakeServer (restart-resilience)."""
    client = FakeRedis(server=server, decode_responses=False)
    return RedisStorage(
        redis=client,
        key_builder=DefaultKeyBuilder(with_destiny=True, with_bot_id=True),
        state_ttl=timedelta(days=7),
        data_ttl=timedelta(days=7),
    )


@dataclass
class FlowTextCallbacks:
    """S4b: consumer callbacks are gone; only text getters remain."""

    prompt_text: Callable[[int, int, str], Awaitable[str]]
    confirm_text: Callable[..., Awaitable[str]]
    manual_prompt_text: Callable[[int, int, str], Awaitable[str]]
    llm_failed_text: Callable[..., Awaitable[str]]


@pytest.fixture
def callbacks() -> FlowTextCallbacks:
    async def prompt(tid: int, cid: int, lang: str) -> str:
        return f"PROMPT lang={lang} cid={cid}"

    async def confirm(
        tid: int,
        cid: int,
        lang: str,
        *,
        original: str,
        normalized: str,
    ) -> str:
        return f"CONFIRM original={original} normalized={normalized} lang={lang}"

    async def manual(tid: int, cid: int, lang: str) -> str:
        return f"MANUAL lang={lang}"

    async def failed(
        tid: int,
        cid: int,
        lang: str,
        *,
        original: str,
        normalized: str,
    ) -> str:
        return f"FAILED original={original} lang={lang}"

    return FlowTextCallbacks(
        prompt_text=prompt,
        confirm_text=confirm,
        manual_prompt_text=manual,
        llm_failed_text=failed,
    )
