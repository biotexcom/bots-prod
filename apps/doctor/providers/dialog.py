"""DoctorDialogProvider — the topic-turn composer (ф5 §4.4).

REQUEST scope: its `CaseHistoryReader` dependency is request-scoped (the advisor
builder is), and the composer itself is a stateless coordinator over repos.
Auto-discovered — zero edits elsewhere.
"""

from __future__ import annotations

from dishka import Provider, Scope, provide

from apps.doctor.config import DoctorRegistry
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from apps.doctor.services.dialog_service import DoctorDialogService
from libs.doctor_link import CaseHistoryReader
from libs.flows.delivered_refs import DeliveredRefsRepo
from libs.flows.observer_proposals import ProposalStateReader
from libs.lab_link import CollectedSetReader
from libs.repositories.protocols import ManagerAuthChecker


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

    # `relay_executor` DELETED (2026-08-17, the no-button rework): the doctor⇄
    # manager correspondence no longer flows through the bot.
