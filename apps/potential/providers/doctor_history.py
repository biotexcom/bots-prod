"""DoctorHistoryProvider — the `CaseHistoryReader` port behind the doctor brain.

REQUEST scope, matching its `AdvisorContextBuilder` dependency (the doctor dialog
resolves the reader per update). Auto-discovered — zero edits elsewhere.
"""

from __future__ import annotations

from dishka import Provider, Scope, provide

from apps.potential.adapters.doctor_history import AdvisorCaseHistoryReader
from apps.potential.services.advisor_context import AdvisorContextBuilder
from apps.potential.services.protocols import CardFetcher
from libs.doctor_link import CaseHistoryReader


class DoctorHistoryProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def case_history(
        self, builder: AdvisorContextBuilder, card_fetcher: CardFetcher
    ) -> CaseHistoryReader:
        return AdvisorCaseHistoryReader(builder, card_fetcher)
