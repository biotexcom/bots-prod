"""§9А(в) provenance (1d Task 17): ref_version / extraction_confidence
(model-supplied, re-validated) · needs_review (CODE-derived) · lab_source
(CODE-filled from the registry) — additive JSONB, old snapshots parse."""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.lab.models.enums import FileVerdict, LabProgram
from apps.lab.models.snapshot import LabSnapshot, build_initial_snapshot
from apps.lab.services.slot_matcher import parameter_from_row as _parameter
from apps.lab.services.slotting import SlotDecision, SlottingInput, apply_slotting

_TODAY = date(2026, 7, 9)
_NOW = datetime(2026, 7, 9, 10, 0, tzinfo=UTC)


def _raw_param(**over: object) -> dict[str, object]:
    raw: dict[str, object] = {
        "name": "ТТГ",
        "value": "2.1",
        "unit": "мкМЕ/мл",
        "reference": "0.4–4.0",
        "flag": "normal",
    }
    raw.update(over)
    return raw


def test_confidence_low_sets_needs_review() -> None:
    p = _parameter(_raw_param(extraction_confidence="low", ref_version="v2"))
    assert p.extraction_confidence == "low"
    assert p.needs_review is True  # CODE-derived, never a model arg
    assert p.ref_version == "v2"


def test_high_confidence_no_review() -> None:
    p = _parameter(_raw_param(extraction_confidence="high"))
    assert p.needs_review is False


def test_unknown_confidence_dropped_to_none() -> None:
    # The schema enum is ADVISORY — re-validated in code.
    p = _parameter(_raw_param(extraction_confidence="perfect"))
    assert p.extraction_confidence is None
    assert p.needs_review is False


def test_lab_source_threaded_into_filled_slot() -> None:
    snap = build_initial_snapshot(LabProgram.DONOR, "X")
    item = snap.slots[0].panel_item
    inp = SlottingInput(
        file_id="f1",
        name_match=True,
        is_form=True,
        in_panel=True,
        form_date=_TODAY,
        decisions=[SlotDecision(panel_item=item, analysis_name="ТТГ")],
        seen_description="ok",
        lab_source="Zilola",  # CODE-supplied by record(), never a model arg
    )
    new_snap, verdict = apply_slotting(snap, inp, today=_TODAY, operator_id=9, now=_NOW)
    assert verdict is FileVerdict.ACCEPTED
    assert new_snap.slots[0].lab_source == "Zilola"


def test_old_snapshot_parses_with_defaults() -> None:
    # Raw 1c-shape jsonb (no provenance keys) → additive defaults (db §20).
    snap = build_initial_snapshot(LabProgram.DONOR, "X")
    raw = snap.model_dump(mode="json")
    for slot in raw["slots"]:
        slot.pop("lab_source", None)
        for p in slot.get("parameters", []):
            p.pop("ref_version", None)
            p.pop("extraction_confidence", None)
            p.pop("needs_review", None)
    parsed = LabSnapshot.model_validate(raw)
    assert parsed.slots[0].lab_source is None


def test_ref_version_threaded() -> None:
    p = _parameter(_raw_param(ref_version="DiaLab-2026"))
    assert p.ref_version == "DiaLab-2026"
    assert _parameter(_raw_param()).ref_version is None
