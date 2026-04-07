"""Shared fixtures for visa topic handler tests."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from libs.config import get_settings
from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from libs.repositories.protocols import ManagerAuthChecker
from visa_bot.features.topic import setup as setup_visa_topic
from visa_bot.services.protocols import GirlCreator, PassportPhotoRecognizer

_settings = get_settings()
VISA_GROUP_ID = _settings.visa.topic_group_id
VISA_THREAD_ID = _settings.visa.topic_thread_id
OWNER_TG_ID = 123456789


def _make_owner() -> Manager:
    return Manager(
        id=1,
        telegram_id=OWNER_TG_ID,
        pseudonym="Owner",
        real_name=None,
        role=ManagerRole.OWNER,
        is_active=True,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


class VisaMockHolder:
    def __init__(self) -> None:
        self.manager_auth = AsyncMock(spec=ManagerAuthChecker)
        self.manager_auth.get_by_telegram_id.side_effect = lambda tid: (
            _make_owner() if tid == OWNER_TG_ID else None
        )
        self.ocr: AsyncMock = AsyncMock(spec=PassportPhotoRecognizer)
        self.girl_creator: AsyncMock = AsyncMock(spec=GirlCreator)


class _VisaMockProvider(Provider):
    scope = Scope.REQUEST

    def __init__(self, holder: VisaMockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def manager_auth(self) -> ManagerAuthChecker:
        return self._holder.manager_auth

    @provide
    def ocr(self) -> PassportPhotoRecognizer:
        return self._holder.ocr

    @provide
    def girl_creator(self) -> GirlCreator:
        return self._holder.girl_creator


@pytest.fixture
def visa_holder() -> VisaMockHolder:
    return VisaMockHolder()


@pytest_asyncio.fixture
async def visa_dp(visa_holder: VisaMockHolder) -> AsyncIterator[Dispatcher]:
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(setup_visa_topic())
    container = make_async_container(_VisaMockProvider(visa_holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()


def visa_bot_kwargs() -> dict[str, Any]:
    """Common kwargs for MockTelegramBot targeting the visa topic."""
    return {
        "chat_id": VISA_GROUP_ID,
        "chat_type": "supergroup",
        "message_thread_id": VISA_THREAD_ID,
    }
