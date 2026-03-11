"""Shared fixtures for service tests."""

import pytest_asyncio
from fakeredis.aioredis import FakeRedis

from call_bot.services.webhook_result_store import WebhookResultStore


@pytest_asyncio.fixture
async def webhook_store() -> WebhookResultStore:
    redis = FakeRedis()
    return WebhookResultStore(redis)
