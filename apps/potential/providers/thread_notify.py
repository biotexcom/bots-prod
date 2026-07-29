"""ThreadNotifyProvider — the correspondence thread's posting service.

APP scope, the `DoctorDispatchProvider` precedent: the sinks that consume it are
APP-scoped themselves, and an APP dependency cannot resolve REQUEST providers.
Auto-discovered via `get_all_providers()` — zero edits elsewhere.
"""

from __future__ import annotations

import asyncpg
from aiogram import Bot
from dishka import Provider, Scope, provide

from apps.potential.repositories.redis_potential_session import (
    RedisPotentialSession,
)
from apps.potential.services.thread_notify import ThreadNotifier
from libs.core.config import Settings
from libs.files.link_tokens import LinkTokenService


class ThreadNotifyProvider(Provider):
    @provide(scope=Scope.APP)
    def notifier(
        self,
        pool: asyncpg.Pool,
        bot: Bot,
        session: RedisPotentialSession,
        links: LinkTokenService,
        settings: Settings,
    ) -> ThreadNotifier:
        return ThreadNotifier(
            pool,
            bot=bot,
            session=session,
            links=links,
            domain=settings.domain,
        )
