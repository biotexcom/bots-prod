"""Doctor board providers — APP scope throughout (dispatch runs outside any
Telegram update: sink f&f / sweep; pool-only repos, APP-scoped GroupSender /
TopicService deps — the LabSinkProvider / DI §15 precedent)."""

from __future__ import annotations

import asyncpg
from dishka import Provider, Scope, provide

from apps.doctor.config import DoctorRegistry
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.services.board_service import DoctorBoardService
from apps.doctor.services.delivery import (
    CLOUD_UPLOAD_CAP_BYTES,
    LOCAL_UPLOAD_CAP_BYTES,
    DoctorDeliveryService,
)
from libs.core.config import Settings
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
        self, board: DoctorBoardService, blob: BlobStore, settings: Settings
    ) -> DoctorDeliveryService:
        # D6 upload cap follows the bot's transport: behind a local Bot API
        # server (`lab.bot_api_base_url` set — the same switch that puts the
        # WHOLE Bot on it, `libs/providers/infra.py`) uploads go to 2000 MB, so
        # a full УЗИ clip re-uploads and rides inside the documents album; on
        # the cloud API the 50 MB cap stands and the video posts alone, last.
        cap = (
            LOCAL_UPLOAD_CAP_BYTES
            if settings.lab.bot_api_base_url
            else CLOUD_UPLOAD_CAP_BYTES
        )
        return DoctorDeliveryService(board=board, blob=blob, upload_cap_bytes=cap)
