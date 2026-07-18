"""Doctor dispatch provider — the DoctorDispatcher port impl (APP scope)."""

from __future__ import annotations

from dishka import Provider, Scope, provide

from apps.doctor.adapters.doctor_link import BoardDoctorDispatcher
from apps.doctor.config import DoctorRegistry
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.services.board_service import DoctorBoardService
from apps.doctor.services.delivery import DoctorDeliveryService
from libs.doctor_link import DoctorDispatcher
from libs.flows.delivered_refs import DeliveredRefsRepo
from libs.lab_link import CollectedSetReader
from libs.telegram.group_sender import GroupSender


class DoctorDispatchProvider(Provider):
    """Provides the DoctorDispatcher (the potential→doctor port impl)."""

    @provide(scope=Scope.APP)
    def dispatcher(
        self,
        registry: DoctorRegistry,
        reader: CollectedSetReader,
        case_repo: DoctorCaseRepository,
        board: DoctorBoardService,
        delivery: DoctorDeliveryService,
        sender: GroupSender,
        delivered: DeliveredRefsRepo,
    ) -> DoctorDispatcher:
        return BoardDoctorDispatcher(
            registry=registry,
            reader=reader,
            case_repo=case_repo,
            board=board,
            delivery=delivery,
            sender=sender,
            delivered=delivered,
        )
