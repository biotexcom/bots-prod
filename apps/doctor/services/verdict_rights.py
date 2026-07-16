"""Who may pronounce a verdict (ф5 §4.16-B3; f7 — the `kind=verdict` slice).

The rights live in CODE, not in the brain and not in the keyboard: a tap IS
pronouncing, so the same resolution runs on every button press AND inside
`record_response`. Since f7 the full per-kind table lives in
`decision_rights.resolve_decision_actor` (the owner matrix, 2026-07-16);
`resolve_verdict_actor` delegates as the `kind=verdict` slice — a nurse is
always refused HERE (her repeat-entry right is a different matrix row).
Anyone else — a manager, a stranger — resolves to None.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar

from libs.doctor_link import ClinicianKind

if TYPE_CHECKING:
    from apps.doctor.config import DoctorRegistry
    from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
    from libs.doctor_link import DoctorLinkDuty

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
    duty: DoctorLinkDuty,
    tg_group_id: int,
    group_db_id: int,
    telegram_id: int,
) -> VerdictActor | None:
    """The actor behind a VERDICT in THIS group, or None when he has no right —
    the `kind=verdict` slice of the f7 decision matrix."""
    # Function-level import: decision_rights imports the actor types from THIS
    # module — the delegation must not close an import cycle.
    from apps.doctor.services.decision_rights import (
        DecisionKind,
        resolve_decision_actor,
    )

    return await resolve_decision_actor(
        registry,
        repo,
        kind=DecisionKind.VERDICT,
        duty=duty,
        tg_group_id=tg_group_id,
        group_db_id=group_db_id,
        telegram_id=telegram_id,
    )
