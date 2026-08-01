"""Typed lab-send snapshot (design §2.1) — stored as `lab_sends.snapshot jsonb`.

The DB is the source of truth (the topic is a disposable rendering). One
`LabSnapshot` per send holds the per-panel-item `Slot`s (filled by the operator
via `record_analysis`) plus an append-only `FileTrail` of every file seen.
Deviations are a DERIVED view over filled slots' parameters — never stored
separately, so they cannot drift. Frozen Pydantic; immutable updates via
`model_copy`.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from apps.lab.features.board.panels import panel_items
from apps.lab.models.enums import FileVerdict, LabProgram


class Parameter(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    value: str
    unit: str
    reference: str
    flag: Literal["normal", "above", "below"]
    # 1d §9А(в) provenance — additive, old snapshots parse via defaults
    # (database.md §20). `reference` stays AS PRINTED on the form.
    ref_version: str | None = None
    extraction_confidence: Literal["high", "medium", "low"] | None = None
    needs_review: bool = False  # CODE-derived: confidence == "low"


class Slot(BaseModel):
    model_config = ConfigDict(frozen=True)

    panel_item: str  # the PanelItem.id this slot covers
    # 1d §9А(в): which lab produced the fill — CODE fills from the registry
    # (lab_partners.name), never a model arg.
    lab_source: str | None = None
    filled: bool = False
    stale: bool = False  # filled by a form older than the fresh threshold
    file_id: str | None = None
    form_date: date | None = None
    analysis_name: str | None = None
    parameters: list[Parameter] = Field(default_factory=list)
    filled_by: int | None = None
    filled_at: datetime | None = None
    # ф3 §4.1 УЗИ storage — additive, old jsonb parses via defaults (database.md
    # §20 principle; this is the lab-send `snapshot` jsonb, not candidate_events).
    # `conclusion`/`recommendation` are the «Заключение:»/«Рекомендовано:» text
    # verbatim; `has_finding` is the reader's judgment (names a pathology vs «не
    # выявлено») — read once by `finding_entries()` to emit a `kind="finding"`
    # deviation; renders read the derived `Deviation.kind`, not this flag.
    conclusion: str | None = None
    recommendation: str | None = None
    has_finding: bool = False


class FileTrail(BaseModel):
    model_config = ConfigDict(frozen=True)

    file_id: str
    verdict: FileVerdict
    form_date: date | None
    seen_description: str
    processed_at: datetime
    # fix-2b §4.3: set when the verdict is REJECTED_DUPLICATE_FOREIGN — the
    # poller repaint re-renders the named warning idempotently. Additive —
    # old jsonb parses via the defaults (database.md §20).
    duplicate_of_contact_id: int | None = None
    duplicate_of_name: str | None = None


class LabSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True)

    version: int = 1
    program: LabProgram
    passport_name: str | None
    slots: list[Slot]
    trail: list[FileTrail] = Field(default_factory=list)
    collected: bool = False
    collected_by: int | None = None
    collected_at: datetime | None = None
    # H2: the collected milestone was reported to the sink. Additive — old jsonb
    # parses via the default (database.md §20); replayed until True.
    collected_reported: bool = False
    # the pinned unified checklist card in the personal topic (fix-2 §4.11 — the
    # deleted animated N/M header was replaced by this card) — process-agnostic so
    # the poller / a restart edits the same message instead of re-posting.
    header_message_id: int | None = None
    # F2-54: the board card's current expand/collapse state — an
    # auto-refresh (file accepted, sweep repaint) must repaint the card IN
    # its current view, never silently re-collapse it. Additive; old jsonb
    # parses via the default (database.md §20).
    board_expanded: bool = False


def build_initial_snapshot(
    program: LabProgram, passport_name: str | None
) -> LabSnapshot:
    """One empty `Slot` per panel item — the first-intake STATE."""
    return LabSnapshot(
        program=program,
        passport_name=passport_name,
        slots=[Slot(panel_item=item.id) for item in panel_items(program)],
    )


def merge_snapshot_for_program(snap: LabSnapshot, program: LabProgram) -> LabSnapshot:
    """Re-cut the panel for a NEW program (fix-3 §4.14), keeping what survives.

    primary-and-transition §4.6 gave it a SECOND role: it is also the
    carry-forward constructor for a top-up round, seeding the new panel from
    the previous round's final snapshot so she is never asked twice.

    A slot the new panel still asks for travels whole — the operator's fills are
    hers, not the program's. A slot the new panel does not ask for drops, and a
    new requirement joins empty. The result carries the new program and the new
    panel's own order, so every counter and render follows it.
    """
    by_id = {slot.panel_item: slot for slot in snap.slots}
    slots = [
        by_id.get(item.id) or Slot(panel_item=item.id) for item in panel_items(program)
    ]
    return snap.model_copy(update={"program": program, "slots": slots})


def deviations(snap: LabSnapshot) -> list[tuple[str, Parameter]]:
    """Derived view: every filled slot's parameter whose flag is not normal,
    paired with its slot's panel_item id. Surfaced to the manager in LAB3."""
    return [
        (slot.panel_item, p)
        for slot in snap.slots
        if slot.filled
        for p in slot.parameters
        if p.flag != "normal"
    ]


def finding_entries(snap: LabSnapshot) -> list[dict[str, object]]:
    """Derived view (ф3 §4.4): one finding dict per filled slot flagged
    `has_finding` AND whose PANEL kind is `ultrasound` (ф4 carry-forward 4: a
    finding is a УЗИ conclusion — an analysis slot flagged has_finding, e.g. blood
    group, is not one). The RU `label` is read from `panels.py` on the LAB side so
    the manager-facing term travels in the sink payload — `potential` never imports
    `panels.py` (boundary-safe). Consumed by `_report_collected`."""
    items = {item.id: item for item in panel_items(snap.program)}
    return [
        {
            "kind": "finding",
            "panel_item": slot.panel_item,
            "label": items[slot.panel_item].label_ru
            if slot.panel_item in items
            else "",
            "finding_text": slot.conclusion or "",
        }
        for slot in snap.slots
        if slot.filled
        and slot.has_finding
        and slot.panel_item in items
        and items[slot.panel_item].kind == "ultrasound"
    ]
