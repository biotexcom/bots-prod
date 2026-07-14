"""libs/doctor_link — the ONLY potential→doctor seam (ф4 design D3/§4.4).

Imports: stdlib/typing/dataclasses + `libs.lab_link` (the program literal) ONLY
— drift-locked. `apps/potential` dispatches a collected girl to her doctor
through `DoctorDispatcher` without importing `apps.doctor`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

from libs.lab_link import LabLinkProgram

type DoctorLinkDuty = Literal["surrogate_verdict", "donor_verdict"]


class DoctorNotConfiguredError(LookupError):
    """No active PRIMARY doctor_duties row for the routed duty — the trigger
    logs, the sweep keeps retrying; after the owner seeds the registry AND
    restarts the bot (the registry is an APP-scope boot snapshot — see
    `DoctorRegistryProvider`) the pending girls dispatch themselves (§4.1-5)."""


@dataclass(frozen=True, slots=True)
class DispatchResult:
    """The outcome of one dispatch — the fold discriminator + HISTORY slots."""

    case_id: int
    doctor_id: int
    round_no: int
    duty: DoctorLinkDuty  # C1 — the fold's 1st/2nd discriminator
    slots: tuple[tuple[str, str], ...]  # C16 — (slot_id, label_ru) for HISTORY


class DoctorDispatcher(Protocol):
    """Deliver a collected girl's card + files into the right doctor's group."""

    async def dispatch_case(
        self,
        *,
        contact_id: int,
        program: LabLinkProgram,
        send_id: int,
        girl_name: str,
        manager: str | None,
    ) -> DispatchResult: ...
