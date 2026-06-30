"""Lab DI providers (decision §5). The registry + TopicService are APP-scoped
(long-lived, config / infra-backed); the repository and the per-action services
are REQUEST-scoped like every other feature. TopicService is libs machinery
provided here for now — when the doctor conduit also needs it (MED-DOC) it moves
to libs untouched."""

from __future__ import annotations

import asyncpg
from aiogram import Bot
from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from apps.lab.config import build_lab_registry
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.board_service import BoardService
from apps.lab.services.send_service import SendService
from apps.lab.services.topic_sweep_source import LabOverdueTopicSource
from libs.core.config import Settings
from libs.core.lab_registry import LabConfig
from libs.topics.topic_service import TopicService


class LabProvider(Provider):
    @provide(scope=Scope.APP)
    def registry(self, settings: Settings) -> dict[int, LabConfig]:
        return build_lab_registry(settings)

    @provide(scope=Scope.APP)
    def topic_service(self, bot: Bot, redis: Redis) -> TopicService:
        return TopicService(bot, redis)

    @provide(scope=Scope.REQUEST)
    def lab_repo(self, pool: asyncpg.Pool) -> LabRepository:
        return LabRepository(pool)

    @provide(scope=Scope.REQUEST)
    def send_service(
        self,
        repo: LabRepository,
        bot: Bot,
        registry: dict[int, LabConfig],
        topic_service: TopicService,
    ) -> SendService:
        return SendService(
            repo=repo, bot=bot, registry=registry, topic_service=topic_service
        )

    @provide(scope=Scope.REQUEST)
    def board_service(
        self,
        repo: LabRepository,
        topic_service: TopicService,
        bot: Bot,
        registry: dict[int, LabConfig],
    ) -> BoardService:
        return BoardService(
            repo=repo, topic_service=topic_service, bot=bot, registry=registry
        )

    @provide(scope=Scope.REQUEST)
    def overdue_source(
        self, repo: LabRepository, registry: dict[int, LabConfig]
    ) -> LabOverdueTopicSource:
        return LabOverdueTopicSource(repo, registry)
