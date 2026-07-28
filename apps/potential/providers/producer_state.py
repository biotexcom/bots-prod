"""ProducerStateProvider — the 🧪 dialog's code-composed STATE blocks.

REQUEST scope: it reads live data (active labs, the doctor registry) for one
turn and holds no state of its own. Auto-discovered via `get_all_providers()`
— zero edits elsewhere (DI rule 6).
"""

from __future__ import annotations

from dishka import Provider, Scope, provide

from apps.potential.services.producer_state import ProducerStateSource
from apps.potential.repositories.lab_partners_reader import LabPartnersReader
from libs.doctor_link import DoctorDispatcher


class ProducerStateProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def producer_state(
        self, labs: LabPartnersReader, doctors: DoctorDispatcher
    ) -> ProducerStateSource:
        return ProducerStateSource(labs=labs, doctors=doctors)
