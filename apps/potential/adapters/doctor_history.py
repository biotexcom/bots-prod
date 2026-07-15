"""AdvisorCaseHistoryReader — the potential-side adapter of the `CaseHistoryReader`
port (ф5 §4.5).

The doctor brain needs two things this side owns: the girl's DOCTOR-scope
chronology (the advisor builder already filters it — medical slice only, never
manager internals) and whether her donor age gate is open (age math lives in
`compute_program_age_block`, and `apps/doctor` may never import it). Both cross
the seam as plain text/booleans.
"""

from __future__ import annotations

import structlog

from apps.potential.services.advisor_context import AdvisorContextBuilder, HistoryScope
from apps.potential.services.protocols import CardFetcher
from libs.doctor_link import CaseBrainFacts

logger = structlog.get_logger(__name__)

# The advisor builder's own block separator (our format, both sides in-repo).
_STATE_LABEL = "\nCURRENT STATE:\n"


class AdvisorCaseHistoryReader:
    """DOCTOR-scope history + the donor age-gate line, for the doctor brain."""

    __slots__ = ("_builder", "_fetcher")

    def __init__(self, builder: AdvisorContextBuilder, fetcher: CardFetcher) -> None:
        self._builder = builder
        self._fetcher = fetcher

    async def case_brain_facts(self, contact_id: int) -> CaseBrainFacts:
        """The girl's DOCTOR-scope history + her donor age-gate line, as text."""
        ctx = await self._builder.build_advisor_context(
            contact_id=contact_id, telegram_id=0, scope=HistoryScope.DOCTOR
        )
        history = ctx.split(_STATE_LABEL, 1)[0]
        # telegram_id is logging-only on this reader (card_service.py) — the
        # doctor conduit has no manager in context here.
        card = await self._fetcher.fetch_card(contact_id=contact_id, telegram_id=0)
        block = card.age_block
        gate_open = (
            block is not None and not block.full_stop and not block.donor_blocked
        )
        age = block.age if block is not None else None
        age_text = f"({age})" if age is not None else "(возраст неизвестен)"
        age_line = (
            f"донор по возрасту: {'открыт' if gate_open else 'закрыт'} {age_text}"
        )
        # ф6 T14: the girl's not-yet-done doctor-plan steps for the ОЖИДАЕТСЯ
        # line (🤒 treatment / 🧪 analyses). The fold already lives on the card.
        plan_remaining_ru = tuple(
            f"{'🤒' if step.step == 'treatment' else '🧪'} {step.text_ru}"
            for step in card.verdict_plan.remaining()
        )
        logger.debug(
            "doctor_brain_facts_built",
            contact_id=contact_id,
            donor_age_gate_open=gate_open,
            plan_remaining=len(plan_remaining_ru),
        )
        return CaseBrainFacts(
            history=history,
            donor_age_gate_open=gate_open,
            age_line_ru=age_line,
            plan_remaining_ru=plan_remaining_ru,
        )
