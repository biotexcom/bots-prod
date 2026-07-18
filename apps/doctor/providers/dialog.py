"""DoctorDialogProvider — the topic-turn composer (ф5 §4.4).

REQUEST scope: its `CaseHistoryReader` dependency is request-scoped (the advisor
builder is), and the composer itself is a stateless coordinator over repos.
Auto-discovered — zero edits elsewhere.
"""

from __future__ import annotations

from aiogram import Bot
from dishka import Provider, Scope, provide

from apps.doctor.config import DoctorRegistry
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from apps.doctor.services.dialog_service import DoctorDialogService
from apps.doctor.services.relay_executor import RelayExecutor
from libs.doctor_link import CandidateDoctorSink, CaseHistoryReader
from libs.flows.delivered_refs import DeliveredRefsRepo
from libs.flows.observer_proposals import ProposalPressSide, ProposalStateReader
from libs.lab_link import CollectedSetReader, LabDispatcher
from libs.repositories.protocols import ContactByIdReader, ManagerAuthChecker
from libs.telegram.group_sender import GroupSender


class DoctorDialogProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def dialog_service(
        self,
        registry: DoctorRegistry,
        case_repo: DoctorCaseRepository,
        registry_repo: DoctorRegistryRepository,
        checker: ManagerAuthChecker,
        history: CaseHistoryReader,
        collected: CollectedSetReader,
        proposals: ProposalStateReader,
        delivered: DeliveredRefsRepo,
    ) -> DoctorDialogService:
        return DoctorDialogService(
            registry=registry,
            case_repo=case_repo,
            registry_repo=registry_repo,
            checker=checker,
            history=history,
            collected=collected,
            proposals=proposals,
            delivered=delivered,
        )

    @provide(scope=Scope.REQUEST)
    def relay_executor(  # noqa: PLR0913 — the executor bundles every delivery seam
        self,
        bot: Bot,
        registry: DoctorRegistry,
        proposals: ProposalPressSide,
        sink: CandidateDoctorSink,
        contacts: ContactByIdReader,
        checker: ManagerAuthChecker,
        lab_dispatcher: LabDispatcher,
        sender: GroupSender,
        case_repo: DoctorCaseRepository,
        delivered: DeliveredRefsRepo,
    ) -> RelayExecutor:
        return RelayExecutor(
            bot=bot,
            registry=registry,
            proposals=proposals,
            sink=sink,
            contacts=contacts,
            checker=checker,
            lab_dispatcher=lab_dispatcher,
            sender=sender,
            case_repo=case_repo,
            delivered=delivered,
        )
