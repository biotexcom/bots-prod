"""GroupSender DI — ONE APP-scoped instance for the whole process; per-chat
queues keep the labs (and the future doctor group) independent. Lifecycle:
yield + drain ≤5 s + cancel on shutdown (design §4.1)."""

from __future__ import annotations

from collections.abc import AsyncIterator

from aiogram import Bot
from dishka import Provider, Scope, provide

from libs.telegram.group_sender import GroupSender


class GroupSenderProvider(Provider):
    @provide(scope=Scope.APP)
    async def group_sender(self, bot: Bot) -> AsyncIterator[GroupSender]:
        sender = GroupSender(bot)
        yield sender
        await sender.stop()
