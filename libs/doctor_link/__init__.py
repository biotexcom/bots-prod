"""libs/doctor_link — the ONLY potential→doctor seam (ф4 design D3/§4.4).

Imports: stdlib (enum/dataclasses/typing) + `libs.lab_link` (the program
literal) + `libs.models.enums` (the shared `SpeakerRole` vocabulary, F2-45 — a
leaf enum module) ONLY — drift-locked. `apps/potential` dispatches a collected girl to
her doctor through `DoctorDispatcher` without importing `apps.doctor`; ф5 adds
the REVERSE crossing: `apps/doctor` records the verdict into the girl's event
history through `CandidateDoctorSink` without importing `apps.potential`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal, Protocol

from libs.lab_link import LabLinkProgram
from libs.models.enums import SpeakerRole

type DoctorLinkDuty = Literal["surrogate_verdict", "donor_verdict"]

type ClinicianKind = Literal["doctor", "nurse", "chief_doctor"]

type RoundKindLiteral = Literal["primary", "secondary"]


class DoctorVerdictKind(StrEnum):
    """The verdict vocabulary recorded on the doctor_verdict event."""

    APPROVED = "approved"
    CURE_FIRST = "cure_first"
    REJECTED = "rejected"
    # fix-4 F2-67/F2-68: she fits on what he has SEEN, but the panel is
    # incomplete — the state exists only while something is still owed, so it
    # always carries at least one analyses step (enforced below and at the tool
    # boundary). English snake_case like its siblings; the RU «предварительно
    # подходит» is display text alone.
    PRELIMINARY_APPROVED = "preliminary_approved"


class DoctorCaseNotFoundError(LookupError):
    """f7 §4.11: the girl has no case for the asked duty — she has not reached
    that doctor; `deliver_to_doctor` maps this to a manager-facing refusal."""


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


@dataclass(frozen=True, slots=True)
class QuestionAsk:
    """One doctor-bound question about a girl, as it crosses the seam (f9 §4.3).

    A payload rather than nine keyword arguments: the girl's identity, the
    asking manager and the ride-along files travel together, and the caller
    cannot silently transpose two of them.
    """

    contact_id: int
    program: LabLinkProgram
    text_ru: str
    sender_name: str
    sender_id: int | None
    girl_name: str
    manager: str | None
    passport_file_id: str | None
    files: Sequence[tuple[str, str]] = ()  # (file_id, "photo"|"document")
    # fix-5 F2-68 case-1 (owner 2026-07-26): when she HAS submitted analyses by
    # ask time, ANY doctor-bound question carries them ALL beside the card +
    # passport — the same package case-3 forwards. `send_id` names the cycle
    # whose collected set rides along (None = she has none yet, the original
    # card+passport shape); `supplement` is the prior doctor's conclusion
    # VERBATIM, empty when there is none.
    send_id: int | None = None
    supplement: str = ""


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
        duty: DoctorLinkDuty | None = None,  # None = route by program (today)
        supplement: str | None = None,  # ф6: the doctor-2 «Заключение 1-го врача»
        round_kind: RoundKindLiteral = "primary",  # ф6 T9: secondary rounds
    ) -> DispatchResult: ...

    async def deliver_manager_message(
        self,
        *,
        contact_id: int,
        duty: DoctorLinkDuty,
        text_ru: str,
        sender_name: str,
        # (file_id, "photo"|"document") pairs. fix-2 dropped the legacy single
        # `file` param — it was concatenated into this list anyway.
        files: Sequence[tuple[str, str]] = (),
        reply_to_message_id: int | None = None,
        sender_id: int | None = None,  # f8b row 16: whose words these are
        # F2-45: whose VOICE the topic renders — the icon half of the relayed
        # speech format. A lab answer routed back to a doctor rides LAB_OPERATOR.
        sender_role: SpeakerRole = SpeakerRole.MANAGER,
    ) -> int:
        """f7 §4.11 (Clarify 5): post the manager's named message into the
        girl's case topic for `duty`; returns the posted topic message id.
        Raises `DoctorCaseNotFoundError` when she has no case for that duty."""
        ...

    async def doctor_names(self) -> Mapping[DoctorLinkDuty, str]:
        """fix-6 T5c: the clinic's doctors per duty, by name, straight from the
        registry — `{duty: primary holder's full name}`.

        The manager's producer dialog speaks of doctors BY NAME instead of
        «doctor 1» / «doctor 2», and the names stay DATA: nothing is hardcoded
        in a brain file. An unseeded duty is simply omitted. Keyed by
        `DoctorLinkDuty` (Post-work: a bare `str` let the adapter leak a
        `verdict_override` key no consumer would ever look up).
        """
        ...

    async def ask_question(self, ask: QuestionAsk) -> int:
        """f9 §4.3: deliver a doctor-bound question about the girl; scene 1
        births her case+topic (❓), scene 2 posts into the existing topic.
        Everything routes to doctor 1 (item 5) — routing is not an argument.
        Returns the posted question message id. Raises
        `DoctorNotConfiguredError` on an unseeded registry."""
        ...

    async def cancel_question(
        self,
        *,
        contact_id: int,
        reason_ru: str,
        sender_name: str,
        sender_id: int | None,
    ) -> None:
        """f9 §4.9: deliver the withdrawal reason as a normal named message into
        the girl's doctor-1 topic (NOT pinned — pins are milestones), flip
        ❓→🚫 on the question-stage surfaces and release the sweep hold. Raises
        `DoctorCaseNotFoundError` when she has no doctor-1 case."""
        ...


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

    The invariants are enforced TWICE, on purpose. `record_response` checks them
    first because only it can answer the brain with a directive that names what is
    missing ("ask him what the decision rests on") — a type cannot do that. But
    that leaves the record itself constructible with an empty motivation, no
    evidence, or a cure-first plan that can never close, protected by nothing but
    the discipline of its single caller. `__post_init__` is the backstop: it makes
    a second writer physically unable to store a void verdict, instead of merely
    unlikely to.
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
    # fix-1 F2-59: the doctor's LIVE 1–2 sentence summary for the manager's
    # card, composed fresh each turn. REQUIRED (enforced at the tool boundary)
    # exactly for a BARE approved verdict — approved with an empty plan, where
    # there is otherwise nothing human to show her. Additive + optional so
    # every existing construction site keeps compiling (database.md §20).
    composed_ru: str | None = None
    composed_uz: str | None = None

    def __post_init__(self) -> None:
        # Policy B (f7, owner Q3): motivation + evidence are mandatory ONLY on
        # `rejected`; other kinds record as voiced (empty is valid).
        if self.kind is DoctorVerdictKind.REJECTED and not self.motivation.strip():
            msg = "a rejected verdict without the doctor's motivation is not a verdict"
            raise ValueError(msg)
        if self.kind is DoctorVerdictKind.REJECTED and not self.evidence_file_nos:
            msg = "a rejected verdict must cite the evidence it rests on"
            raise ValueError(msg)
        if len(self.evidence_file_ids) != len(self.evidence_file_nos):
            msg = "every evidence file_no must resolve to exactly one file_id"
            raise ValueError(msg)
        if self.kind is DoctorVerdictKind.CURE_FIRST and not any(
            step.closing for step in self.plan
        ):
            msg = "cure_first without a closing step can never bring the girl back"
            raise ValueError(msg)
        # F2-68 §7: the preliminary state is DEFINED by what is still missing —
        # with no analyses step it is indistinguishable from a bare approved,
        # and nothing would ever bring her back to be decided for real.
        if self.kind is DoctorVerdictKind.PRELIMINARY_APPROVED and not any(
            step.step == "analyses" for step in self.plan
        ):
            msg = "preliminary_approved without an analyses step is a bare approved"
            raise ValueError(msg)
        # fix-4 plan Clarify #4: the case-2 accordion ALWAYS opens with an
        # explicit «▎Предварительно подходит.» intro no plan step can derive —
        # the composed summary is mandatory for preliminary, both languages.
        # The tool boundary (`mcp_tools`) enforces it first; this is the same
        # second-writer backstop its sibling invariants above already have.
        if self.kind is DoctorVerdictKind.PRELIMINARY_APPROVED and not (
            (self.composed_ru or "").strip() and (self.composed_uz or "").strip()
        ):
            msg = (
                "preliminary_approved without its composed summary "
                "shows the manager nothing"
            )
            raise ValueError(msg)


type PreEntryAnswer = Literal["yes", "no"]
"""f9 §4.5 item 8: a pre-entry ruling is a plain yes/no — a month or a
condition rides alongside it (`when_date` / `condition`), never as its own
answer value."""


@dataclass(frozen=True, slots=True)
class PreEntryRuling:
    """A doctor's ruling on a pre-entry question, crossing the seam (f9 §4.6).

    A payload rather than fifteen keyword arguments (the repo's noqa ratchet is
    shrink-only, and these fields travel as one record anyway). `group_key` is
    the observer-proposal row id: it makes a press retry idempotent.

    The deny-needs-motivation invariant is enforced TWICE, on purpose — the
    same split `DoctorVerdictRecord` documents above: the MCP tool checks it
    first (only it can answer the brain with "ask why, once"), and
    `__post_init__` is the backstop that makes a second writer physically
    unable to store a reasonless deny.
    """

    contact_id: int
    case_id: int
    program: LabLinkProgram
    answer: PreEntryAnswer
    when_date: str | None
    condition: str | None
    motivation: str | None
    note: str | None
    full_ru: str
    full_uz: str
    clinician_id: int
    clinician_kind: ClinicianKind
    group_key: int | None
    created_by: int
    dialog_id: int | None

    def __post_init__(self) -> None:
        if self.answer == "no" and not (self.motivation or "").strip():
            msg = "a pre-entry deny without the doctor's motivation is not a ruling"
            raise ValueError(msg)


class CandidateDoctorSink(Protocol):
    """REVERSE port (mirror of CandidateLabSink): apps/doctor records the verdict
    into the girl's event history without importing apps/potential."""

    async def doctor_verdict(self, record: DoctorVerdictRecord) -> None: ...

    async def repeat_entry_decision(  # noqa: PLR0913 — plan-pinned seam signature
        self,
        *,
        contact_id: int,
        case_id: int,
        round_no: int,
        answer: str,
        when_date: str | None,
        note: str | None,
        clinician_id: int,
        clinician_kind: ClinicianKind,
        created_by: int,
        dialog_id: int | None,
        # f9 §4.6: a repeat-entry ruling that ANSWERS a manager question also
        # lands in her card inbox — defaults keep every f7 caller valid.
        full_ru: str = "",
        full_uz: str = "",
        group_key: int | None = None,
    ) -> tuple[int, int | None]:
        """f7 §4.6: record a repeat-entry ruling; returns the candidate_events
        row id (the fate row's effect_event_id) + the id of the open manager
        question it answered (None when none was open) — the caller threads it
        into the ruling cascade exactly like `pre_entry_decision` (f9 §4.6)."""
        ...

    async def pre_entry_decision(
        self, ruling: PreEntryRuling
    ) -> tuple[int, int | None]:
        """f9 §4.6: record the pre-entry ruling and, when it answers an open
        question, deliver the answer into the manager's card inbox. Returns
        (ruling event id, answered question event id or None)."""
        ...

    async def program_switched_by_doctor(
        self,
        *,
        contact_id: int,
        program: str,
        prev_program: str | None,
        motivation: str,
        created_by: int,
        dialog_id: int | None,
    ) -> int:
        """f7 §4.6: the doctor-decided program switch — the EXISTING
        `program_switched` event with decided_by='doctor' + the additive
        `motivation` payload key; returns the candidate_events row id."""
        ...

    async def doctor_message(  # noqa: PLR0913 — plan-pinned seam signature
        self,
        *,
        contact_id: int,
        recipient: str,  # "manager" → DOCTOR_MESSAGE | "lab" → LAB_MESSAGE
        case_id: int,
        doctor_id: int,
        text_ru: str,
        text_uz: str,
        sender_name: str,
        file_ids: list[str],
        topic_message_id: int,
        group_key: int,
        answers_event_id: int | None,
        dialog_id: int | None,
        created_by: int,
    ) -> int:
        """f7 §4.10/§4.12: one delivered relay = one event. `recipient` picks
        the event type: manager → DOCTOR_MESSAGE(direction='doctor'), lab →
        LAB_MESSAGE(direction='doctor'). `answers_event_id` names the answered
        question's candidate event (the m-anchor); the adapter resolves its
        `topic_message_id` into `answers_topic_message_id` (Clarify 2).
        Returns the candidate_events row id."""
        ...


@dataclass(frozen=True, slots=True)
class CaseBrainFacts:
    """First-turn brain facts computed potential-side (boundary: age math +
    advisor history live there)."""

    history: str  # the HISTORY block text (DOCTOR scope)
    donor_age_gate_open: bool
    age_line_ru: str  # ready STATE line, e.g. "донор по возрасту: открыт (24)"
    # ф6 T14: the girl's not-yet-done doctor-plan steps (🧪/🤒 + text_ru), for
    # the ОЖИДАЕТСЯ line. Additive + defaulted (older callers stay valid).
    plan_remaining_ru: tuple[str, ...] = ()
    # f7 §4.11 (Clarify 2): the manager's still-unanswered questions, each
    # pre-tokenized `[m<event_id>] <text_ru>` for the STATE `open questions:`
    # line — the brain copies the token verbatim into `answers_ref`.
    open_questions_ru: tuple[str, ...] = ()


class CaseHistoryReader(Protocol):
    """Read the girl's doctor-scope brain facts across the boundary."""

    async def case_brain_facts(self, contact_id: int) -> CaseBrainFacts: ...
