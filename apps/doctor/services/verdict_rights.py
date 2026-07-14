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

from apps.doctor.config import DoctorRegistry
from apps.doctor.models.enums import DoctorDutyKind
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from libs.doctor_link import ClinicianKind


@dataclass(frozen=True, slots=True)
class VerdictActor:
    """The clinician a verdict is attributed to. `clinician_id` is the row id in
    the clinician's own table — `doctor_partners.id` for a doctor / главврач,
    `nurses.id` for a nurse — and `clinician_kind` names which."""

    clinician_id: int
    clinician_kind: ClinicianKind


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
    for row in registry.duties:
        if row.tg_group_id != tg_group_id or row.doctor_telegram_id != telegram_id:
            continue
        kind: ClinicianKind = (
            "chief_doctor" if row.duty is DoctorDutyKind.VERDICT_OVERRIDE else "doctor"
        )
        return VerdictActor(clinician_id=row.doctor_id, clinician_kind=kind)

    if not repeat_flag:
        # ф5: the nurse's right never activates (no repeat-entry flag exists yet).
        return None
    nurse_id = await repo.nurse_id_of_group(
        group_db_id=group_db_id, telegram_id=telegram_id
    )
    if nurse_id is None:
        return None
    return VerdictActor(clinician_id=nurse_id, clinician_kind="nurse")
