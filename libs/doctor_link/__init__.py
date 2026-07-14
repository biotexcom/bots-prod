"""libs/doctor_link — the ONLY potential→doctor seam (ф4 design D3/§4.4).

Imports: stdlib (enum/dataclasses/typing) + `libs.lab_link` (the program
literal) ONLY — drift-locked. `apps/potential` dispatches a collected girl to
her doctor through `DoctorDispatcher` without importing `apps.doctor`; ф5 adds
the REVERSE crossing: `apps/doctor` records the verdict into the girl's event
history through `CandidateDoctorSink` without importing `apps.potential`.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal, Protocol

from libs.lab_link import LabLinkProgram

type DoctorLinkDuty = Literal["surrogate_verdict", "donor_verdict"]

type ClinicianKind = Literal["doctor", "nurse", "chief_doctor"]


class DoctorVerdictKind(StrEnum):
    """The 3-valued verdict vocabulary recorded on the doctor_verdict event."""

    APPROVED = "approved"
    CURE_FIRST = "cure_first"
    REJECTED = "rejected"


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


@dataclass(frozen=True, slots=True)
class VerdictPlanStep:
    """One executable plan step of a verdict (parent §4.7-4 three forms)."""

    order: int
    step: Literal["treatment", "analyses"]  # 🤒 / 🧪 — which manager flow executes
    text_ru: str
    text_uz: str
    closing: bool  # the cure-first closing 🧪 step (parent §4.8-6)
    drug: str | None = None
    dose: str | None = None
    duration: str | None = None


@dataclass(frozen=True, slots=True)
class DoctorVerdictRecord:
    """One pronounced verdict, as it crosses the seam into the girl's history.

    `duty` is the fold discriminator (doctor-1 vs doctor-2); `evidence_file_nos`
    are the numbers the doctor confirmed and `evidence_file_ids` the ids the CODE
    resolved them to (the model never carries an id); `clinician_id` is the row id
    in the table `clinician_kind` names.
    """

    contact_id: int
    case_id: int
    doctor_id: int
    round_no: int
    program: LabLinkProgram
    duty: DoctorLinkDuty
    kind: DoctorVerdictKind
    motivation: str
    reason_code: str
    evidence_file_ids: list[str]
    evidence_file_nos: list[int]
    plan: list[VerdictPlanStep]
    clinician_id: int
    clinician_kind: ClinicianKind
    created_by: int


class CandidateDoctorSink(Protocol):
    """REVERSE port (mirror of CandidateLabSink): apps/doctor records the verdict
    into the girl's event history without importing apps/potential."""

    async def doctor_verdict(self, record: DoctorVerdictRecord) -> None: ...


@dataclass(frozen=True, slots=True)
class CaseBrainFacts:
    """First-turn brain facts computed potential-side (boundary: age math +
    advisor history live there)."""

    history: str  # the HISTORY block text (DOCTOR scope)
    donor_age_gate_open: bool
    age_line_ru: str  # ready STATE line, e.g. "донор по возрасту: открыт (24)"


class CaseHistoryReader(Protocol):
    """Read the girl's doctor-scope brain facts across the boundary."""

    async def case_brain_facts(self, contact_id: int) -> CaseBrainFacts: ...
