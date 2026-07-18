"""Doctor board providers — APP scope throughout (dispatch runs outside any
Telegram update: sink f&f / sweep; pool-only repos, APP-scoped GroupSender /
TopicService deps — the LabSinkProvider / DI §15 precedent)."""

from __future__ import annotations

import asyncpg
from dishka import Provider, Scope, provide

from apps.doctor.config import DoctorRegistry
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.services.board_service import DoctorBoardService
from apps.doctor.services.delivery import DoctorDeliveryService
from libs.flows.delivered_refs import DeliveredRefsRepo
from libs.storage.blob import BlobStore
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService


class DoctorBoardProvider(Provider):
    """Provides the doctor case repo, board service, and delivery sender."""

    @provide(scope=Scope.APP)
    def case_repo(self, pool: asyncpg.Pool) -> DoctorCaseRepository:
        return DoctorCaseRepository(pool)

    @provide(scope=Scope.APP)
    def board(
        self,
        case_repo: DoctorCaseRepository,
        topics: TopicService,
        sender: GroupSender,
        registry: DoctorRegistry,
        delivered: DeliveredRefsRepo,
    ) -> DoctorBoardService:
        return DoctorBoardService(
            case_repo=case_repo,
            topics=topics,
            sender=sender,
            registry=registry,
            delivered=delivered,
        )

    @provide(scope=Scope.APP)
    def delivery(
        self, board: DoctorBoardService, blob: BlobStore
    ) -> DoctorDeliveryService:
        return DoctorDeliveryService(board=board, blob=blob)
