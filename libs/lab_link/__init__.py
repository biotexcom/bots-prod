"""libs/lab_link — the ONLY potential→lab seam (foundation §17). Imports
stdlib/typing ONLY (drift-locked)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal, Protocol

# The media 3-way, spelled locally: this port is stdlib-only (drift-locked
# `test_port_boundary`), and Literal types are structural — this IS the same
# type as `libs.models.enums.FileKind` to mypy.
type FileKind = Literal["photo", "video", "document"]

type LabLinkProgram = Literal["surrogate", "surrogate_donor", "donor"]
# The closed cancel-reason set (H4: the drift IS the type check) — the lab
# side branches on "rescheduled" (hard-delete the board card, F2-35); any
# other member keeps the tombstone edit.
type LabCancelReason = Literal["rescheduled", "closed_by_manager"]


@dataclass(frozen=True, slots=True)
class RelayOrigin:
    """f8c R4: where a doctor question delivered into the lab came FROM, so the
    lab's answer can route back to that doctor. Written onto the delivered
    `manager_msg` ref; read when the lab's girl-topic answer resolves its
    addressee (the old General commit path died with fix-3 §4.19).
    `contact_id`+`duty` present → girl-bound doctor delivery; else
    `doctor_group_id` present → a girl-less post into that group's General
    thread (the R4 legal target). Stdlib-only (port drift-lock)."""

    pid: int
    contact_id: int | None
    case_id: int | None
    duty: str | None  # "surrogate_verdict" | "donor_verdict"
    doctor_group_id: int | None  # tg group id

    def dump(self) -> dict[str, int | str | None]:
        return {
            "pid": self.pid,
            "contact_id": self.contact_id,
            "case_id": self.case_id,
            "duty": self.duty,
            "doctor_group_id": self.doctor_group_id,
        }

    @classmethod
    def parse(cls, raw: object) -> RelayOrigin | None:
        """Rebuild from a delivered-ref `origin` blob; None on a malformed or
        legacy shape, so the caller refuses at the press gate instead of raising
        mid-delivery (the `TriggerSpan.parse` precedent). Valid = int `pid` AND
        one of the two documented branches: girl-bound (`contact_id`+`duty`) or
        girl-less (`doctor_group_id`)."""
        if not isinstance(raw, dict) or not isinstance(raw.get("pid"), int):
            return None
        contact_id = raw.get("contact_id")
        case_id = raw.get("case_id")
        duty = raw.get("duty")
        doctor_group_id = raw.get("doctor_group_id")
        girl_bound = isinstance(contact_id, int) and isinstance(duty, str)
        if not girl_bound and not isinstance(doctor_group_id, int):
            return None
        return cls(
            pid=raw["pid"],
            contact_id=contact_id if isinstance(contact_id, int) else None,
            case_id=case_id if isinstance(case_id, int) else None,
            duty=duty if isinstance(duty, str) else None,
            doctor_group_id=(
                doctor_group_id if isinstance(doctor_group_id, int) else None
            ),
        )


class LabNotLoadedError(LookupError):
    """The lab id passed the LIVE-table seatbelt but is missing from the lab
    side's boot-time registry snapshot (row inserted / re-activated without a
    restart). Raised BEFORE any row is written — safe to refuse cleanly."""


class LabChannelClosedError(LookupError):
    """Her round is CLOSED and its topic has been swept — a delivery must not
    rebuild it (lab-one §4.4). A NEW dispatch opens a fresh channel."""


class LabDispatcher(Protocol):
    async def create_send(
        self,
        *,
        contact_id: int,
        lab_id: int,
        program: LabLinkProgram,
        passport_file_id: str,
        passport_name: str,
        appointment_date: date,
        # primary-and-transition §4.6: a post-primaries top-up starts from the
        # previous round's final snapshot, re-cut for the new program — the lab
        # collects only what is missing, in ANY lab. None = today's empty panel.
        carry_from_send_id: int | None = None,
        # queue §9a iii (C7): the round this one REPLACES. Its card, its topic
        # and its pinned header move to this send instead of a second pair being
        # posted beside them — the girl is the same girl, only the date moved.
        reschedule_of: int | None = None,
    ) -> int: ...
    async def cancel_send(self, send_id: int, *, reason: LabCancelReason) -> None: ...
    # fix-3 §4.8 (item o): the girl's IDENTITY changed on the potential side —
    # a transfer to another manager, or a corrected passport name. The lab's
    # board card and topic title carry both, so they repaint from state.
    async def repaint_identity(self, send_id: int) -> None: ...
    # primary-and-transition §4.4 (was fix-3 §4.14 item n): she switched program
    # while her panel is still EMPTY — the lab re-cuts it and repaints board +
    # topic instead of the send being cancelled and re-dispatched. From her
    # first ACCEPTED analysis the switch is refused on the manager side (§4.3),
    # and the
    # lab-side belt refuses any panel that already holds a fill, so this never
    # arrives mid-collection.
    async def rebuild_send_program(
        self, send_id: int, program: LabLinkProgram
    ) -> None: ...
    async def deliver(
        self,
        *,
        lab_id: int | None = None,  # f7: None → resolved from the send row
        # fix-3 §4.19 (item t): a delivery ALWAYS lands in a girl's topic — the
        # General thread is board-only, so there is no girl-less destination
        # left and the type says so.
        send_id: int,
        text_uz: str,
        files: list[tuple[str, FileKind]],  # (file_id, snapshot 3-way kind)
        reply_to_message_id: int | None = None,  # f7: native quote anchor
        sender_id: int | None = None,  # f8b row 16: whose words these are
        origin: RelayOrigin | None = None,  # f8c R4: back-route for a doctor question
    ) -> int: ...  # the posted topic message_id — the C12 Q↔A anchor


class CandidateLabSink(Protocol):
    """REVERSE port (1d §D-4.1): the lab side reports milestones back into
    the girl's event history without importing the potential domain. Sink
    failures must never break the lab UI — callers catch + page the topic."""

    async def lab_came(
        self, *, contact_id: int, send_id: int, came_on: date
    ) -> None: ...
    async def lab_no_show(
        self, *, contact_id: int, send_id: int, on_date: date
    ) -> None: ...
    # primary-and-transition §4.1: the round's first ACCEPTED analysis — the
    # boundary from which the program stops being the manager's to change.
    # Fired on EVERY accept; the adapter keeps one row per send.
    async def analysis_accepted(
        self,
        *,
        contact_id: int,
        send_id: int,
        panel_item: str,
        accepted_on: date,
    ) -> None: ...
    async def analyses_collected(
        self,
        *,
        contact_id: int,
        send_id: int,
        collected_on: date,
        # str | None | bool — the §9А provenance fields ride along
        deviations: list[dict[str, object]],
        # fix-1 F2-59: the operator's live manager-card summary, REQUIRED by
        # the tool boundary when every result is normal. Optional here so the
        # signature stays backwards-compatible (database.md §20).
        composed_ru: str | None = None,
        composed_uz: str | None = None,
    ) -> None: ...
    async def blood_type_verified(
        self, *, contact_id: int, value: str, file_id: str
    ) -> None: ...
    async def lab_message(
        self,
        *,
        contact_id: int,
        send_id: int | None,
        text_uz: str,
        text_ru: str,
        file_ids: list[str],
        reply_to_message_id: int | None = None,
        created_by: int = 0,
    ) -> None: ...
    # lab-one §4.3: her lab channel is GONE — the swept topic took the whole
    # conversation with it, so the manager's side must stop offering to write
    # into it. The thread HISTORY on her card stays; only the affordance dies.
    async def lab_channel_closed(self, *, contact_id: int, send_id: int) -> None: ...


# --- ф4 read port: the doctor conduit reads a collected lab set ---------------
# The doctor side (apps/doctor) reads one girl's fully-collected lab work over
# this port — the ONLY lab→doctor crossing (apps/doctor never imports apps/lab).
# Primitives + literals only; the selection rule (C2) is already applied on the
# lab side so the doctor never touches panels or snapshots.


@dataclass(frozen=True, slots=True)
class CollectedParameter:
    """One measured analysis parameter, flagged normal / above / below."""

    name: str
    value: str
    unit: str
    reference: str
    flag: Literal["normal", "above", "below"]


@dataclass(frozen=True, slots=True)
class CollectedFile:
    """One file of a collected slot, already resolved to kind + storage refs."""

    file_id: str
    file_kind: Literal["photo", "document", "video"]
    size_bytes: int | None
    gs_uri: str | None


@dataclass(frozen=True, slots=True)
class CollectedSlot:
    """One filled panel slot with its files + medical content, for delivery."""

    slot_id: str  # PanelItem.id
    label_ru: str  # rides the seam as text (potential never imports panels)
    kind: Literal["analysis", "ultrasound"]
    is_document: bool  # анкета pages
    form_date: date | None
    conclusion: str | None
    recommendation: str | None
    has_finding: bool
    parameters: tuple[CollectedParameter, ...]
    files: tuple[CollectedFile, ...]  # selection rule already applied (C2)


@dataclass(frozen=True, slots=True)
class CollectedSet:
    """One girl's fully-collected lab work — the doctor delivery source."""

    send_id: int
    program: LabLinkProgram
    passport_file_id: str
    passport_name: str | None
    slots: tuple[CollectedSlot, ...]


class CollectedSetReader(Protocol):
    """Read the collected lab set for a send (the doctor delivery source)."""

    async def collected_set(self, send_id: int) -> CollectedSet: ...
