"""pending_verdict — is a doctor still owed a verdict for this girl? (ф4 §4.1-4).

A pure, reusable read over the folded card: while a doctor conclusion is
outstanding (`awaiting_conclusion`), the manager cannot close her analyses stage
(the close seatbelt reads this).
"""

from __future__ import annotations

from typing import Literal

from apps.potential.models.card_data import PotentialCardData

type PendingDoctor = Literal["doctor_1st", "doctor_2nd"]


def pending_doctor_verdict(card: PotentialCardData) -> PendingDoctor | None:
    """Which doctor stage still awaits a conclusion, or None."""
    if card.doctor_1st.awaiting_conclusion:
        return "doctor_1st"
    if card.doctor_2nd.awaiting_conclusion:
        return "doctor_2nd"
    return None
