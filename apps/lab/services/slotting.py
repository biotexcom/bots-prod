"""The pure CODE authority for intake (design §1 AI/code split, reuse §5).

NO I/O — every decision here is deterministic given the structured input + the
current snapshot + today's date. This is the determinism guarantee: freshness,
duplicate/replace, the per-file verdict, and completeness never depend on a
model. Since lab-one §4.12 the `SlottingInput` is built by `slot_matcher.py`
(pure code over the eye's reading — name-match / is-form / which slot); this
module still decides everything age- and dedup-related. Property/mutation
tested.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date, datetime

from apps.lab.features.board.panels import AFC_SLOT_ID, panel_items
from apps.lab.models.duplicate import ForeignDuplicate
from apps.lab.models.enums import FileVerdict, Freshness
from apps.lab.models.snapshot import FileTrail, LabSnapshot, Parameter, Slot

# fix-1 D4 (owner 2026-07-06): «Старше 2 недель не принимаем — 2 недели дают
# запас на праздники». The 8-60-day «accepted-stale» band is DEAD; its enum
# members stay legacy-read only.
#
# The env override exists for the DEV STAND only (owner 2026-08-07: his real
# test blanks are months old and the live acceptance needs them to pass) — the
# stand launcher exports it; prod never sets it, tests never set it, so the
# shipped rule stays 14 everywhere that matters.
MAX_AGE_DAYS = int(os.environ.get("LAB_MAX_AGE_DAYS_OVERRIDE", "14"))


def classify_freshness(form_date: date, today: date) -> Freshness:
    """≤14d FRESH · else TOO_OLD (rejected). Undated forms never reach here —
    the caller treats form_date=None as FRESH (unchanged behaviour)."""
    return (
        Freshness.FRESH
        if (today - form_date).days <= MAX_AGE_DAYS
        else Freshness.TOO_OLD
    )


@dataclass(frozen=True, slots=True)
class SlotDecision:
    """One operator-decided slot fill (which panel item, the analysis, its rows)."""

    panel_item: str
    analysis_name: str
    parameters: list[Parameter] = field(default_factory=list)
    # ф3 §4.2 УЗИ storage — the sonographer's verdict text + the reader's judgment.
    conclusion: str | None = None
    recommendation: str | None = None
    has_finding: bool = False
    # ф3 §4.2 donor-pelvic AFC seatbelt: the operator sets this False only for a
    # `us_pelvis_afc` бланк that omits the antral-follicle count. Defaults True so
    # every other slot is unaffected.
    afc_present: bool = True


@dataclass(frozen=True, slots=True)
class DobMismatch:
    """The form printed a full birthdate and it is NOT hers (lab-dob-cross-check
    §4.4). Lives HERE, not in `slot_matcher`, because `SlottingInput` carries it
    and `slot_matcher` already imports THIS module — the other direction is a
    circular import."""

    printed: date
    passport: date


@dataclass(frozen=True, slots=True)
class UnresolvedRow:
    """One printed item the alias dictionary could not place (the funnel's
    hand-off unit): the printed name, its measured rows, and WHY it is
    unresolved («no_match» / «ambiguous: slot_a, slot_b» / «no_rows» — a
    descriptive conclusion the eye read without a single table row).
    `conclusion` carries that descriptive text so a brain-mapped fill stores
    the whole reading, not just a name."""

    name: str
    parameters: list[Parameter]
    why: str
    conclusion: str | None = None


@dataclass(frozen=True, slots=True)
class SlottingInput:
    """One file's routing facts, fed to the code authority. Built by
    `slot_matcher.match_perception` since lab-one §4.12 (the conversational
    operator answers only escalations and never constructs one of these)."""

    file_id: str
    name_match: bool
    is_form: bool
    in_panel: bool
    form_date: date | None
    decisions: list[SlotDecision]
    seen_description: str
    # LAB2b: set ONLY for video files (the operator's «is this a УЗИ?» judgment).
    # None for photo/PDF — the gate below never fires, so the photo path is
    # unchanged.
    is_ultrasound: bool | None = None
    # 1d §9А(в): CODE-supplied by record() from the registry lab name.
    lab_source: str | None = None
    # fix-1 #13: the file WAS a form/document but could not be read (blur, crop,
    # glare) — resend clearer. Checked FIRST: an unreadable file yields no reliable
    # is_form/name_match, so no later gate may fire.
    unreadable: bool = False
    # fix-2b §4.3: CODE-supplied by record() from the repo lookup — the file's
    # bytes are already SLOTTED for another girl. Checked as the FIRST gate:
    # byte-deterministic and independent of operator judgment, so no later
    # gate may shadow it.
    duplicate_of: ForeignDuplicate | None = None
    # lab-one T15b: the group PRINTED on the form, as the eye read it — carried
    # here so the ф3 blood hook has a road again now that the `record_analysis`
    # tool (its old carrier) is retired. `apply_slotting` ignores it entirely;
    # `record()` enum-validates it before the sink ever sees it.
    blood_group: str | None = None
    # lab-dob-cross-check §4.4: CODE-derived by the matcher — the printed
    # birthdate differs from her passport one. `apply_slotting` rejects on it
    # right after the name gate: the name MATCHED, which is the whole distinction
    # from REJECTED_FOREIGN.
    dob_mismatch: DobMismatch | None = None
    # Owner 2026-08-09 (the hybrid): printed rows/analyses the alias dictionary
    # could NOT place — no slot matched, or two did. They used to be dropped
    # silently (the chlamydia/HbA1c/CMV losses); the intake now hands them to
    # the brain, which picks a panel item BY MEANING or says, humanly, why a
    # row does not belong. `apply_slotting` ignores the field entirely.
    unresolved_rows: list[UnresolvedRow] = field(default_factory=list)
    # Owner 2026-08-17 (exact anketa page order): what the eye saw on THIS
    # anketa sheet — its shape (header|question|trailer) and the page number
    # PRINTED on it, when one is. Journaled into the ANALYSIS_SLOTTED payload
    # so the doctor delivery can lay the листы in their true order instead of
    # upload order. `apply_slotting` ignores both entirely.
    anketa_page_kind: str = ""
    anketa_page_no: int | None = None


def is_complete(snapshot: LabSnapshot) -> bool:
    """Every panel slot filled — the trigger for the AI «collected» check."""
    return all(slot.filled for slot in snapshot.slots)


def _document_slot_ids(snapshot: LabSnapshot) -> frozenset[str]:
    """The panel's DOCUMENT slot ids (анкета) — multi-page, no freshness dedup."""
    return frozenset(
        item.id for item in panel_items(snapshot.program) if item.is_document
    )


def _fill_decisions(
    snapshot: LabSnapshot,
    inp: SlottingInput,
    *,
    operator_id: int,
    now: datetime,
) -> tuple[list[Slot], bool]:
    """Apply every operator decision onto a COPY of the slots. Returns the new slot
    list + whether any slot was filled this call (False → the caller rejects
    DUPLICATE). Same-file re-run is idempotent (J2); a document-slot page repeats
    (ф3 §4.2); a same-or-older dated fill is kept."""
    doc_slot_ids = _document_slot_ids(snapshot)
    slots = list(snapshot.slots)
    by_item = {slot.panel_item: idx for idx, slot in enumerate(slots)}
    filled_any = False
    for decision in inp.decisions:
        idx = by_item.get(decision.panel_item)
        if idx is None:
            continue  # operator named a slot not in this program — skip defensively
        slot = slots[idx]
        if slot.filled and slot.file_id == inp.file_id:
            # §4.11б J2: a re-run of the file that made THIS fill is idempotent —
            # count it filled, rewrite nothing. «Дубликат» means a DIFFERENT file
            # (a poller re-run must never scare the operator with a false 🔁).
            filled_any = True
            continue
        is_doc = decision.panel_item in doc_slot_ids
        if slot.filled and not is_doc and not _is_newer(inp.form_date, slot.form_date):
            continue  # same-or-older than the current fill → keep it (duplicate)
        # ф3 §4.2 анкета multi-page: a DOCUMENT slot has no form_date and its pages
        # legitimately repeat — a different-file_id page is accepted+appended, not
        # date-deduped (the J2 same-file_id idempotency above still no-ops).
        # Owner 2026-08-09: a doc-slot append COUNTS its pages — the card
        # renders «Anketa N fayl» live from `file_count`.
        slots[idx] = slot.model_copy(
            update={
                "filled": True,
                "lab_source": inp.lab_source,
                "stale": False,  # fix-1 D4: the stale band is dead (field kept)
                "file_id": inp.file_id,
                "form_date": inp.form_date,
                "analysis_name": decision.analysis_name,
                "parameters": decision.parameters,
                "conclusion": decision.conclusion,
                "recommendation": decision.recommendation,
                "has_finding": decision.has_finding,
                "filled_by": operator_id,
                "filled_at": now,
                "file_count": (slot.file_count + 1) if (slot.filled and is_doc) else 1,
            }
        )
        filled_any = True
    return slots, filled_any


def _with_trail(
    snapshot: LabSnapshot,
    inp: SlottingInput,
    *,
    verdict: FileVerdict,
    now: datetime,
    slots: list[Slot] | None = None,
    duplicate_of: ForeignDuplicate | None = None,
    printed_dob: date | None = None,
) -> LabSnapshot:
    """`inp` in place of its three unpacked fields (file_id / form_date /
    seen_description): both call sites already hold it, and unpacking three
    fields to re-pack them one line later only bought an argument count the
    ruff `max-args` ratchet then refused."""
    entry = FileTrail(
        file_id=inp.file_id,
        verdict=verdict,
        form_date=inp.form_date,
        seen_description=inp.seen_description,
        processed_at=now,
        duplicate_of_contact_id=(
            duplicate_of.contact_id if duplicate_of is not None else None
        ),
        duplicate_of_name=(
            duplicate_of.display_name if duplicate_of is not None else None
        ),
        printed_dob=printed_dob,
    )
    update: dict[str, object] = {"trail": [*snapshot.trail, entry]}
    if slots is not None:
        update["slots"] = slots
    return snapshot.model_copy(update=update)


def apply_slotting(  # noqa: C901
    snapshot: LabSnapshot,
    inp: SlottingInput,
    *,
    today: date,
    operator_id: int,
    now: datetime,
    file_kind: str | None = None,
) -> tuple[LabSnapshot, FileVerdict]:
    """The whole code rulebook. Returns the NEW snapshot + the file verdict, and
    ALWAYS appends exactly one FileTrail entry (the file is never lost)."""

    def reject(
        verdict: FileVerdict,
        *,
        duplicate_of: ForeignDuplicate | None = None,
        printed_dob: date | None = None,
    ) -> tuple[LabSnapshot, FileVerdict]:
        # `duplicate_of` is stamped on the trail ONLY by the duplicate gate below.
        # Forwarding `inp.duplicate_of` for EVERY reject would make the trail's
        # "named iff REJECTED_DUPLICATE_FOREIGN" invariant depend on the gate
        # ORDER: a future gate hoisted above the duplicate gate would persist
        # e.g. FileTrail(verdict=UNREADABLE, duplicate_of_name="Мария") and the
        # board would print one girl's name on another girl's unreadable file.
        return (
            _with_trail(
                snapshot,
                inp,
                verdict=verdict,
                now=now,
                duplicate_of=duplicate_of,
                printed_dob=printed_dob,
            ),
            verdict,
        )

    if inp.duplicate_of is not None:
        # fix-2b §4.3 FIRST gate: the bytes are already accepted for another
        # girl — reject before any judgment-dependent gate.
        return reject(
            FileVerdict.REJECTED_DUPLICATE_FOREIGN, duplicate_of=inp.duplicate_of
        )

    if inp.unreadable:
        # fix-1 #13: checked SECOND, ahead of every judgment-dependent gate — a
        # file the operator could not read yields no reliable is_form/name_match,
        # so record UNREADABLE and touch no slot.
        return reject(FileVerdict.UNREADABLE)

    is_video = file_kind == "video"
    # УЗИ gate (design §"The fixes" #2, deterministic): VIDEO-ONLY. A video must
    # POSITIVELY be a УЗИ, so both an explicit is_ultrasound=False AND a still-omitted
    # None reject — closing the model-omission bypass. A non-video (photo/PDF) is
    # NEVER gated here: a blood-test document answers is_ultrasound=False under the
    # required-field schema and MUST still slot normally (design pre-mortem:
    # required-for-all must not break the document path; that path stays unchanged).
    if is_video and inp.is_ultrasound is not True:
        return reject(FileVerdict.NOT_AN_ULTRASOUND)
    # is_form does NOT gate a raw video clip — a clip is not a paper form (#3).
    # DOCUMENTS keep the is_form gate (a PDF заключение IS a form).
    if not is_video and not inp.is_form:
        return reject(FileVerdict.NOT_A_FORM)
    if not inp.name_match:
        return reject(FileVerdict.REJECTED_FOREIGN)
    if inp.dob_mismatch is not None:
        # Order is the verdict's MEANING: after `name_match` (the name matched —
        # the distinction the owner requires) and BEFORE in_panel/freshness (it is
        # another girl's form; whether it is fresh or on her list is irrelevant
        # and would mislabel the refusal).
        return reject(
            FileVerdict.REJECTED_WRONG_DOB,
            printed_dob=inp.dob_mismatch.printed,
        )
    if not inp.in_panel or not inp.decisions:
        return reject(FileVerdict.NOT_IN_PANEL)

    freshness = (
        classify_freshness(inp.form_date, today)
        if inp.form_date is not None
        else Freshness.FRESH
    )
    if freshness is Freshness.TOO_OLD:
        return reject(FileVerdict.REJECTED_OLD)

    # ф3 §4.2 donor-pelvic AFC seatbelt (deterministic, code-only): an otherwise-
    # valid donor pelvic УЗИ бланк whose antral-follicle count is missing does NOT
    # close its slot. Placed AFTER the name/form/panel/freshness gates so a
    # foreign/stale file still rejects first; fires only on a would-be-valid fill.
    if any(d.panel_item == AFC_SLOT_ID and not d.afc_present for d in inp.decisions):
        return reject(FileVerdict.MISSING_FOLLICLE_COUNT)

    slots, filled_any = _fill_decisions(snapshot, inp, operator_id=operator_id, now=now)
    if not filled_any:
        return reject(FileVerdict.DUPLICATE)

    verdict = FileVerdict.ACCEPTED
    return (
        _with_trail(snapshot, inp, verdict=verdict, now=now, slots=slots),
        verdict,
    )


def _is_newer(candidate: date | None, existing: date | None) -> bool:
    """A candidate replaces an existing fill only if strictly newer. Missing dates
    never replace a dated fill (and never replace each other)."""
    if candidate is None:
        return False
    if existing is None:
        return True
    return candidate > existing
