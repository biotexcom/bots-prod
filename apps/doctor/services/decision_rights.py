"""Who may DECIDE each decision kind (f7 §4.5 — owner matrix, FINAL 2026-07-16).

The rights live in CODE, per person, per group. Group 1 (the case duty is
`surrogate_verdict`): chief doctor — verdict/repeat-entry/program-switch all
YES; the duty doctor — all YES; a nurse — repeat-entry ONLY. Group 2 (duty
`donor_verdict`): the duty doctor ONLY, for all three kinds — the chief's
override row and the nurses table grant nothing there. Enforced in BOTH layers
(the brain's whose-words-count rule mirrors this table; the code gate is here).
`verdict_rights.resolve_verdict_actor` is the `kind=verdict` slice.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

from apps.doctor.models.enums import DoctorDutyKind
from apps.doctor.services.verdict_rights import (
    ChiefDoctorActor,
    DoctorActor,
    NurseActor,
    VerdictActor,
)

if TYPE_CHECKING:
    from apps.doctor.config import DoctorRegistry
    from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
    from libs.doctor_link import DoctorLinkDuty


class DecisionKind(StrEnum):
    """The decision kinds the matrix gates (f7 §4.5, f9 §4.5)."""

    VERDICT = "verdict"
    REPEAT_ENTRY = "repeat_entry"
    PROGRAM_SWITCH = "program_switch"
    # f9 §4.5: doctor + chief decide in group 1 (the nurse branch below stays
    # repeat-entry-only, so no matrix change is needed for this member).
    PRE_ENTRY = "pre_entry"
    # F2-06: the after-a-reject donor ruling — the press finger stays the duty
    # doctor (resolve_press_actor is kind-blind), so no matrix branch is added.
    DONOR_ANSWER = "donor_answer"


def resolve_press_actor(
    registry: DoctorRegistry, *, tg_group_id: int, telegram_id: int
) -> DoctorActor | None:
    """WHO MAY PRESS the buttons of a decision proposal (f8a §4.1): the group's
    duty doctor ONLY, in BOTH groups, for all kinds. Chief / nurse / manager /
    owner / stranger -> None. This is the FINGER gate — distinct from the VOICED
    matrix (`resolve_voiced_actor`) that decides whose WORDS carry a decision: a
    chief-authored ruling stays recordable, it just waits for the duty doctor's
    press. Pure registry lookup — no repo call, so sync."""
    row = registry.duty_row_for(tg_group_id=tg_group_id, telegram_id=telegram_id)
    if row is None or row.duty is DoctorDutyKind.VERDICT_OVERRIDE:
        return None
    return DoctorActor(clinician_id=row.doctor_id)


async def resolve_voiced_actor(
    registry: DoctorRegistry,
    repo: DoctorRegistryRepository,
    *,
    kind: DecisionKind,
    duty: DoctorLinkDuty,
    tg_group_id: int,
    group_db_id: int,
    telegram_id: int,
) -> VerdictActor | None:
    """The actor behind a decision of `kind` in THIS group, or None (no right).

    `duty` is the CASE's routed duty — it distinguishes group 1
    (`surrogate_verdict`) from group 2 (`donor_verdict`), never the presser's
    own row alone."""
    row = registry.duty_row_for(tg_group_id=tg_group_id, telegram_id=telegram_id)
    if row is not None:
        if row.duty is DoctorDutyKind.VERDICT_OVERRIDE:
            # The chief decides everything in group 1; NOTHING in group 2.
            if duty == "surrogate_verdict":
                return ChiefDoctorActor(clinician_id=row.doctor_id)
            return None
        return DoctorActor(clinician_id=row.doctor_id)
    if kind is DecisionKind.REPEAT_ENTRY and duty == "surrogate_verdict":
        nurse_id = await repo.nurse_id_of_group(
            group_db_id=group_db_id, telegram_id=telegram_id
        )
        if nurse_id is not None:
            return NurseActor(clinician_id=nurse_id)
    return None
