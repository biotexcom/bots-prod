"""compute_program_age_block — ONE home for every age/program block (fix-3 §4.5).

Owner architecture (разбор 07-08): one rule — many consumers. Card mode,
button styling, handler guards, the MCP tool gates and the advisor STATE all
derive from THIS pure function on every render/call; nobody paints buttons by
command. Flags only — each consumer keeps its own wording."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Literal

from apps.potential.common.constants import (
    DONOR_AGE_MAX_INCLUSIVE,
    SURROGATE_AGE_MAX_INCLUSIVE,
)
from libs.core.timezone import business_today
from libs.models.age import age_from_dob

# The effective programs whose DIF is not injected HERE (donor ДИФ is never
# injected; сурмама+донор gets it later in Kyiv) — fix-3 §4.5D.
_DIF_BLOCKED_PROGRAMS: frozenset[str] = frozenset({"donor", "surrogate_donor"})


class AgeSource(StrEnum):
    PASSPORT = "passport"
    ANKETA = "anketa"


@dataclass(frozen=True, slots=True)
class ProgramAgeBlock:
    age: int | None
    source: AgeSource | None  # which age we are looking at
    full_stop: bool  # PASSPORT age > 40 → hard stop (AGE_STOP)
    soft_age_warning: bool  # ANKETA-only age > 40 (no passport DOB)
    donor_blocked_by: Literal["age", "doctor"] | None
    dif_blocked_by_program: bool  # effective program ∈ {donor, surrogate_donor}

    @property
    def donor_blocked(self) -> bool:
        """Donor programs closed. Derived — never a field, so the ‹blocked
        flag› and ‹cause› can never disagree on a hand-built instance."""
        return self.donor_blocked_by is not None


def compute_program_age_block(
    *,
    dob: date | None,
    anketa_age: int | None,
    effective_program: str | None,
    donor_rejected: bool,
    today: date | None = None,
) -> ProgramAgeBlock:
    t = today if today is not None else business_today()
    age: int | None
    source: AgeSource | None
    if dob is not None:
        age, source = age_from_dob(dob, today=t), AgeSource.PASSPORT
    elif anketa_age is not None:
        age, source = anketa_age, AgeSource.ANKETA
    else:
        age, source = None, None
    over_max = age is not None and age > SURROGATE_AGE_MAX_INCLUSIVE
    donor_blocked_by: Literal["age", "doctor"] | None
    if donor_rejected:
        donor_blocked_by = "doctor"
    elif age is not None and age > DONOR_AGE_MAX_INCLUSIVE:
        donor_blocked_by = "age"
    else:
        donor_blocked_by = None
    return ProgramAgeBlock(
        age=age,
        source=source,
        full_stop=source is AgeSource.PASSPORT and over_max,
        soft_age_warning=source is AgeSource.ANKETA and over_max,
        donor_blocked_by=donor_blocked_by,
        dif_blocked_by_program=effective_program in _DIF_BLOCKED_PROGRAMS,
    )
