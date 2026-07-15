"""Who may pronounce a verdict (ф5 §4.16-B3).

The rights live in CODE, not in the brain and not in the keyboard: a tap IS
pronouncing, so the same resolution runs on every button press AND inside
`record_response`. Resolution order — the group's active duty holder (a doctor),
the главврач (`verdict_override` duty — the last word on ADMISSION), then a nurse
but ONLY for a repeat girl (ф5 passes `repeat_flag=False` everywhere: the
repeat-entry machinery lands in ф9, so she is always politely refused).
Anyone else — a manager, a stranger — resolves to None.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from apps.doctor.config import DoctorRegistry
from apps.doctor.models.enums import DoctorDutyKind
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from libs.doctor_link import ClinicianKind

# The actor is a SUM TYPE (post-work type review): each variant pins WHICH
# table its `clinician_id` row lives in as a ClassVar discriminator, so an
# id/kind mismatch is unrepresentable — there is no constructor that takes a
# free-floating kind. Consumers keep reading `.clinician_id`/`.clinician_kind`.


@dataclass(frozen=True, slots=True)
class DoctorActor:
    """The group's duty doctor — `clinician_id` is a `doctor_partners.id` row."""

    clinician_id: int
    clinician_kind: ClassVar[ClinicianKind] = "doctor"


@dataclass(frozen=True, slots=True)
class ChiefDoctorActor:
    """The главврач (`verdict_override` duty) — `clinician_id` is a
    `doctor_partners.id` row."""

    clinician_id: int
    clinician_kind: ClassVar[ClinicianKind] = "chief_doctor"


@dataclass(frozen=True, slots=True)
class NurseActor:
    """A nurse (repeat-girl right only) — `clinician_id` is a `nurses.id` row."""

    clinician_id: int
    clinician_kind: ClassVar[ClinicianKind] = "nurse"


type VerdictActor = DoctorActor | ChiefDoctorActor | NurseActor


async def resolve_verdict_actor(
    registry: DoctorRegistry,
    repo: DoctorRegistryRepository,
    *,
    tg_group_id: int,
    group_db_id: int,
    telegram_id: int,
    repeat_flag: bool,
) -> VerdictActor | None:
    """The actor behind a verdict in THIS group, or None when he has no right."""
    row = registry.duty_row_for(tg_group_id=tg_group_id, telegram_id=telegram_id)
    if row is not None:
        if row.duty is DoctorDutyKind.VERDICT_OVERRIDE:
            return ChiefDoctorActor(clinician_id=row.doctor_id)
        return DoctorActor(clinician_id=row.doctor_id)

    if not repeat_flag:
        # ф5: the nurse's right never activates (no repeat-entry flag exists yet).
        return None
    nurse_id = await repo.nurse_id_of_group(
        group_db_id=group_db_id, telegram_id=telegram_id
    )
    if nurse_id is None:
        return None
    return NurseActor(clinician_id=nurse_id)
