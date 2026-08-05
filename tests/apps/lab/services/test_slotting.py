from datetime import date, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from apps.lab.models.enums import FileVerdict, Freshness, LabProgram
from apps.lab.models.snapshot import LabSnapshot, build_initial_snapshot
from apps.lab.services.slotting import (
    DobMismatch,
    SlotDecision,
    SlottingInput,
    apply_slotting,
    classify_freshness,
    is_complete,
)

T = date(2026, 6, 26)
NOW = datetime(2026, 6, 26)


@pytest.mark.parametrize(
    "delta,expected",
    [
        (0, Freshness.FRESH),
        (14, Freshness.FRESH),  # boundary: exactly 2 weeks → accepted
        (15, Freshness.TOO_OLD),  # boundary: 15 days → rejected
        (61, Freshness.TOO_OLD),
    ],
)
def test_freshness_boundaries(delta: int, expected: Freshness) -> None:
    assert classify_freshness(T - timedelta(days=delta), T) is expected


def _input(**kw: object) -> SlottingInput:
    base: dict[str, object] = {
        "file_id": "f1",
        "name_match": True,
        "is_form": True,
        "in_panel": True,
        "form_date": T,
        "decisions": [],
        "seen_description": "qon tahlili",
        "is_ultrasound": None,
    }
    base.update(kw)
    return SlottingInput(**base)  # type: ignore[arg-type]


def _snap() -> LabSnapshot:
    return build_initial_snapshot(LabProgram.DONOR, passport_name="X")


def test_foreign_name_rejected_kept_in_trail() -> None:
    snap, verdict = apply_slotting(
        _snap(), _input(name_match=False), today=T, operator_id=1, now=NOW
    )
    assert verdict is FileVerdict.REJECTED_FOREIGN
    assert snap.trail[-1].verdict is FileVerdict.REJECTED_FOREIGN
    assert all(not s.filled for s in snap.slots)


def test_not_a_form_rejected() -> None:
    snap, verdict = apply_slotting(
        _snap(), _input(is_form=False), today=T, operator_id=1, now=NOW
    )
    assert verdict is FileVerdict.NOT_A_FORM
    assert all(not s.filled for s in snap.slots)


def test_unreadable_records_trail_without_touching_slots() -> None:
    # fix-1 #13: the FIRST gate — an unreadable file yields no reliable
    # is_form/name_match, so it records UNREADABLE and never fills a slot.
    snap, verdict = apply_slotting(
        _snap(),
        _input(
            name_match=False,
            is_form=False,
            in_panel=False,
            seen_description="rasm xira — qayta yuboring",
            unreadable=True,
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.UNREADABLE
    assert snap.trail[-1].verdict is FileVerdict.UNREADABLE
    assert all(not s.filled for s in snap.slots)


def test_accepted_fills_slot() -> None:
    item = next(s.panel_item for s in _snap().slots)
    snap, verdict = apply_slotting(
        _snap(),
        _input(
            decisions=[
                SlotDecision(panel_item=item, analysis_name="AMH", parameters=[])
            ]
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.ACCEPTED
    assert any(s.filled and s.panel_item == item for s in snap.slots)


def test_same_file_rerecord_is_accepted_not_duplicate() -> None:
    # §4.11б J2: re-recording the SAME file that already filled a slot is
    # idempotent — ACCEPTED, state unchanged, never a false «Дубликат» (a poller
    # re-run of a recorded file must not scare the operator with 🔁).
    item = next(s.panel_item for s in _snap().slots)
    d = [SlotDecision(panel_item=item, analysis_name="AMH", parameters=[])]
    snap1, _ = apply_slotting(
        _snap(),
        _input(file_id="f1", form_date=T, decisions=d),
        today=T,
        operator_id=1,
        now=NOW,
    )
    snap2, verdict = apply_slotting(
        snap1,
        _input(file_id="f1", form_date=T, decisions=d),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.ACCEPTED
    assert snap2.slots == snap1.slots  # state unchanged
    assert snap2.trail[-1].verdict is FileVerdict.ACCEPTED


def test_10_day_old_form_is_plain_accepted() -> None:
    # fix-1 D4: the 8-60-day «accepted-stale» band is DEAD — a 10-day form is
    # plainly ACCEPTED, never flagged stale.
    item = next(s.panel_item for s in _snap().slots)
    snap, verdict = apply_slotting(
        _snap(),
        _input(
            form_date=T - timedelta(days=10),
            decisions=[
                SlotDecision(panel_item=item, analysis_name="AMH", parameters=[])
            ],
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.ACCEPTED
    slot = next(s for s in snap.slots if s.panel_item == item)
    assert slot.filled and slot.stale is False


def test_older_duplicate_does_not_replace() -> None:
    item = next(s.panel_item for s in _snap().slots)
    d = [SlotDecision(panel_item=item, analysis_name="AMH", parameters=[])]
    snap1, _ = apply_slotting(
        _snap(), _input(form_date=T, decisions=d), today=T, operator_id=1, now=NOW
    )
    snap2, verdict = apply_slotting(
        snap1,
        _input(file_id="f2", form_date=T - timedelta(days=5), decisions=d),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.DUPLICATE
    slot = next(s for s in snap2.slots if s.panel_item == item)
    assert slot.file_id == "f1"  # kept the newer original


def test_same_date_is_duplicate() -> None:
    item = next(s.panel_item for s in _snap().slots)
    d = [SlotDecision(panel_item=item, analysis_name="AMH", parameters=[])]
    snap1, _ = apply_slotting(
        _snap(),
        _input(file_id="f1", form_date=T, decisions=d),
        today=T,
        operator_id=1,
        now=NOW,
    )
    snap2, verdict = apply_slotting(
        snap1,
        _input(file_id="f2", form_date=T, decisions=d),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.DUPLICATE
    slot = next(s for s in snap2.slots if s.panel_item == item)
    assert slot.file_id == "f1"  # same date does NOT replace


def test_newer_replaces() -> None:
    item = next(s.panel_item for s in _snap().slots)
    d = [SlotDecision(panel_item=item, analysis_name="AMH", parameters=[])]
    snap1, _ = apply_slotting(
        _snap(),
        _input(file_id="f1", form_date=T - timedelta(days=5), decisions=d),
        today=T,
        operator_id=1,
        now=NOW,
    )
    snap2, verdict = apply_slotting(
        snap1,
        _input(file_id="f2", form_date=T, decisions=d),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.ACCEPTED
    slot = next(s for s in snap2.slots if s.panel_item == item)
    assert slot.file_id == "f2"


def test_too_old_rejected() -> None:
    item = next(s.panel_item for s in _snap().slots)
    snap, verdict = apply_slotting(
        _snap(),
        _input(
            form_date=T - timedelta(days=90),
            decisions=[
                SlotDecision(panel_item=item, analysis_name="AMH", parameters=[])
            ],
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.REJECTED_OLD
    assert all(not s.filled for s in snap.slots)


def test_not_in_panel_rejected() -> None:
    snap, verdict = apply_slotting(
        _snap(), _input(in_panel=False), today=T, operator_id=1, now=NOW
    )
    assert verdict is FileVerdict.NOT_IN_PANEL
    assert all(not s.filled for s in snap.slots)


def test_is_complete_true_only_when_all_filled() -> None:
    snap = build_initial_snapshot(LabProgram.DONOR, passport_name=None)
    assert not is_complete(snap)
    slots = [s.model_copy(update={"filled": True}) for s in snap.slots]
    assert is_complete(snap.model_copy(update={"slots": slots}))


def test_is_complete_false_when_partially_filled() -> None:
    # Distinguishes all() from any(): one filled, the rest empty → NOT complete.
    snap = build_initial_snapshot(LabProgram.DONOR, passport_name=None)
    slots = list(snap.slots)
    slots[0] = slots[0].model_copy(update={"filled": True})
    assert not is_complete(snap.model_copy(update={"slots": slots}))


def test_in_panel_but_no_decisions_rejected_not_in_panel() -> None:
    # in_panel=True yet the operator supplied zero slot decisions → NOT_IN_PANEL
    # (exercises the `or not inp.decisions` clause independently of in_panel).
    snap, verdict = apply_slotting(
        _snap(),
        _input(in_panel=True, decisions=[]),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.NOT_IN_PANEL
    assert all(not s.filled for s in snap.slots)


@settings(max_examples=80)
@given(delta=st.integers(min_value=0, max_value=400))
def test_apply_slotting_always_appends_exactly_one_trail_entry(delta: int) -> None:
    item = next(s.panel_item for s in _snap().slots)
    snap, _ = apply_slotting(
        _snap(),
        _input(
            form_date=T - timedelta(days=delta),
            decisions=[
                SlotDecision(panel_item=item, analysis_name="AMH", parameters=[])
            ],
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert len(snap.trail) == 1


def test_video_not_an_ultrasound_rejected_kept_in_trail() -> None:
    # A VIDEO the operator marks not-ultrasound (is_ultrasound=False) is rejected.
    # The gate is video-only, so file_kind="video" is required to exercise it.
    snap, verdict = apply_slotting(
        _snap(),
        _input(is_ultrasound=False),
        today=T,
        operator_id=1,
        now=NOW,
        file_kind="video",
    )
    assert verdict is FileVerdict.NOT_AN_ULTRASOUND
    assert snap.trail[-1].verdict is FileVerdict.NOT_AN_ULTRASOUND
    assert all(not s.filled for s in snap.slots)


def test_video_that_is_an_ultrasound_fills_slot() -> None:
    item = next(s.panel_item for s in _snap().slots)
    snap, verdict = apply_slotting(
        _snap(),
        _input(
            is_ultrasound=True,
            form_date=None,
            decisions=[
                SlotDecision(panel_item=item, analysis_name="US", parameters=[])
            ],
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.ACCEPTED
    assert any(s.filled and s.panel_item == item for s in snap.slots)


def test_photo_path_unaffected_when_is_ultrasound_none() -> None:
    # is_ultrasound defaults to None for photo/PDF → the gate never fires.
    item = next(s.panel_item for s in _snap().slots)
    _, verdict = apply_slotting(
        _snap(),
        _input(
            decisions=[
                SlotDecision(panel_item=item, analysis_name="AMH", parameters=[])
            ]
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.ACCEPTED


@settings(max_examples=60)
@given(is_us=st.booleans())
def test_video_gate_is_decisive(is_us: bool) -> None:
    item = next(s.panel_item for s in _snap().slots)
    snap, verdict = apply_slotting(
        _snap(),
        _input(
            is_ultrasound=is_us,
            form_date=None,
            decisions=[
                SlotDecision(panel_item=item, analysis_name="US", parameters=[])
            ],
        ),
        today=T,
        operator_id=1,
        now=NOW,
        file_kind="video",
    )
    if is_us:
        assert verdict is FileVerdict.ACCEPTED
    else:
        assert verdict is FileVerdict.NOT_AN_ULTRASOUND
        assert all(not s.filled for s in snap.slots)


def test_video_with_omitted_is_ultrasound_rejected() -> None:
    # The core fix: a video whose is_ultrasound the model OMITTED (None) is
    # rejected — file_kind tells CODE it is a video that must be positively a УЗИ.
    snap, verdict = apply_slotting(
        _snap(),
        _input(is_ultrasound=None, form_date=None),
        today=T,
        operator_id=1,
        now=NOW,
        file_kind="video",
    )
    assert verdict is FileVerdict.NOT_AN_ULTRASOUND
    assert snap.trail[-1].verdict is FileVerdict.NOT_AN_ULTRASOUND
    assert all(not s.filled for s in snap.slots)


def test_video_is_form_false_still_accepted() -> None:
    # is_form does NOT gate a raw video clip (it is not a paper form). A УЗИ video
    # with is_form=False is accepted once the УЗИ gate passes.
    item = next(s.panel_item for s in _snap().slots)
    _, verdict = apply_slotting(
        _snap(),
        _input(
            is_ultrasound=True,
            is_form=False,
            form_date=None,
            decisions=[
                SlotDecision(panel_item=item, analysis_name="US", parameters=[])
            ],
        ),
        today=T,
        operator_id=1,
        now=NOW,
        file_kind="video",
    )
    assert verdict is FileVerdict.ACCEPTED


def test_document_is_form_false_still_rejected() -> None:
    # DOCUMENTS keep the is_form gate — a PDF заключение IS a form.
    _, verdict = apply_slotting(
        _snap(),
        _input(is_form=False),
        today=T,
        operator_id=1,
        now=NOW,
        file_kind="document",
    )
    assert verdict is FileVerdict.NOT_A_FORM


def test_document_is_ultrasound_false_still_slots() -> None:
    # Regression (LAB2d post-work): a blood-test DOCUMENT answers is_ultrasound=False
    # under the required-field schema. The УЗИ gate is VIDEO-ONLY, so a non-video
    # is_ultrasound=False must NOT be rejected — it slots normally (design pre-mortem:
    # required-for-all must not break the already-working document path).
    item = next(s.panel_item for s in _snap().slots)
    snap, verdict = apply_slotting(
        _snap(),
        _input(
            is_ultrasound=False,
            is_form=True,
            decisions=[
                SlotDecision(panel_item=item, analysis_name="CBC", parameters=[])
            ],
        ),
        today=T,
        operator_id=1,
        now=NOW,
        file_kind="document",
    )
    assert verdict is FileVerdict.ACCEPTED
    assert any(s.filled and s.panel_item == item for s in snap.slots)


@settings(max_examples=60)
@given(is_us=st.sampled_from([True, False, None]))
def test_video_gate_accepts_iff_ultrasound(is_us: bool | None) -> None:
    item = next(s.panel_item for s in _snap().slots)
    snap, verdict = apply_slotting(
        _snap(),
        _input(
            is_ultrasound=is_us,
            form_date=None,
            decisions=[
                SlotDecision(panel_item=item, analysis_name="US", parameters=[])
            ],
        ),
        today=T,
        operator_id=1,
        now=NOW,
        file_kind="video",
    )
    if is_us is True:
        assert verdict is FileVerdict.ACCEPTED
    else:
        assert verdict is FileVerdict.NOT_AN_ULTRASOUND
        assert all(not s.filled for s in snap.slots)


def test_foreign_duplicate_rejected_first_even_when_unreadable() -> None:
    # fix-2b §4.3: the guard is the FIRST gate — byte-deterministic, so not
    # even `unreadable` may shadow it. Trail carries the other girl.
    from apps.lab.models.duplicate import ForeignDuplicate

    snap, verdict = apply_slotting(
        _snap(),
        _input(
            unreadable=True,
            duplicate_of=ForeignDuplicate(contact_id=7, display_name="Karimova A"),
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.REJECTED_DUPLICATE_FOREIGN
    entry = snap.trail[-1]
    assert entry.verdict is FileVerdict.REJECTED_DUPLICATE_FOREIGN
    assert entry.duplicate_of_contact_id == 7
    assert entry.duplicate_of_name == "Karimova A"
    assert all(not s.filled for s in snap.slots)


def test_foreign_duplicate_beats_video_gate() -> None:
    from apps.lab.models.duplicate import ForeignDuplicate

    _snap_out, verdict = apply_slotting(
        _snap(),
        _input(
            is_ultrasound=None,
            form_date=None,
            duplicate_of=ForeignDuplicate(contact_id=9, display_name="X"),
        ),
        today=T,
        operator_id=1,
        now=NOW,
        file_kind="video",
    )
    assert verdict is FileVerdict.REJECTED_DUPLICATE_FOREIGN


def test_no_duplicate_flag_keeps_existing_behaviour() -> None:
    # duplicate_of defaults to None → the accepted path is untouched.
    item = next(s.panel_item for s in _snap().slots)
    snap, verdict = apply_slotting(
        _snap(),
        _input(
            decisions=[
                SlotDecision(panel_item=item, analysis_name="AMH", parameters=[])
            ]
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.ACCEPTED
    assert snap.trail[-1].duplicate_of_contact_id is None
    assert snap.trail[-1].duplicate_of_name is None


def test_old_trail_json_parses_without_duplicate_fields() -> None:
    # database.md §20: additive JSONB — a pre-fix-2b trail entry parses via
    # defaults (old snapshots must never brick the board).
    from apps.lab.models.snapshot import FileTrail

    entry = FileTrail.model_validate(
        {
            "file_id": "f",
            "verdict": "accepted",
            "form_date": None,
            "seen_description": "x",
            "processed_at": "2026-07-08T10:00:00+05:00",
        }
    )
    assert entry.duplicate_of_contact_id is None
    assert entry.duplicate_of_name is None


def test_afc_seatbelt_blocks_donor_pelvic_without_count() -> None:
    # ф3 §4.2: a donor pelvic УЗИ бланк with no antral-follicle count does NOT
    # close the slot — verdict MISSING_FOLLICLE_COUNT, slot stays open, the file
    # is kept in the trail (never lost).
    snap, verdict = apply_slotting(
        _snap(),
        _input(
            seen_description="kichik tos UZI",
            decisions=[
                SlotDecision(
                    panel_item="us_pelvis_afc",
                    analysis_name="УЗИ малого таза",
                    afc_present=False,
                )
            ],
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.MISSING_FOLLICLE_COUNT
    slot = next(s for s in snap.slots if s.panel_item == "us_pelvis_afc")
    assert slot.filled is False
    assert len(snap.trail) == 1


def test_afc_present_true_closes_slot() -> None:
    snap, verdict = apply_slotting(
        _snap(),
        _input(
            decisions=[
                SlotDecision(
                    panel_item="us_pelvis_afc",
                    analysis_name="УЗИ малого таза",
                    afc_present=True,
                )
            ],
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.ACCEPTED
    slot = next(s for s in snap.slots if s.panel_item == "us_pelvis_afc")
    assert slot.filled is True


def test_uzi_fields_stored_on_filled_slot() -> None:
    snap, verdict = apply_slotting(
        _snap(),
        _input(
            decisions=[
                SlotDecision(
                    panel_item="us_breast",
                    analysis_name="УЗИ молочных желёз",
                    conclusion="аденомиоз",
                    recommendation="контроль через 6 мес",
                    has_finding=True,
                )
            ],
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.ACCEPTED
    slot = next(s for s in snap.slots if s.panel_item == "us_breast")
    assert slot.conclusion == "аденомиоз"
    assert slot.recommendation == "контроль через 6 мес"
    assert slot.has_finding is True


def test_anketa_second_page_accepted_not_duplicate() -> None:
    # ф3 §4.2: анкета is a DOCUMENT slot — a second (undated) page with a
    # different file_id is ACCEPTED and appended, not flagged DUPLICATE.
    d = [SlotDecision(panel_item="anketa", analysis_name="Анкета")]
    snap1, v1 = apply_slotting(
        _snap(),
        _input(file_id="fA", form_date=None, decisions=d),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert v1 is FileVerdict.ACCEPTED
    snap2, v2 = apply_slotting(
        snap1,
        _input(file_id="fB", form_date=None, decisions=d),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert v2 is FileVerdict.ACCEPTED
    slot = next(s for s in snap2.slots if s.panel_item == "anketa")
    assert slot.filled is True


def test_afc_seatbelt_after_foreign_gate() -> None:
    # The seatbelt must NOT shadow the earlier name gate: a foreign file targeting
    # the AFC slot with afc_present=False still rejects as REJECTED_FOREIGN.
    _, verdict = apply_slotting(
        _snap(),
        _input(
            name_match=False,
            decisions=[
                SlotDecision(
                    panel_item="us_pelvis_afc",
                    analysis_name="УЗИ малого таза",
                    afc_present=False,
                )
            ],
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.REJECTED_FOREIGN


def test_afc_seatbelt_after_freshness_gate() -> None:
    # The seatbelt must NOT shadow the earlier freshness gate: a STALE donor pelvic
    # file with afc_present=False still rejects as REJECTED_OLD (ask for a fresh
    # form), NOT MISSING_FOLLICLE_COUNT (ask to add the count). Pins the documented
    # gate order (freshness BEFORE seatbelt) so it can't silently invert.
    _, verdict = apply_slotting(
        _snap(),
        _input(
            form_date=T - timedelta(days=90),
            decisions=[
                SlotDecision(
                    panel_item="us_pelvis_afc",
                    analysis_name="УЗИ малого таза",
                    afc_present=False,
                )
            ],
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.REJECTED_OLD


def test_afc_seatbelt_drops_sibling_decision_in_same_file() -> None:
    # The seatbelt rejects the WHOLE file: when one file carries an incomplete AFC
    # decision AND an otherwise-valid sibling decision, NO decision is applied — the
    # sibling slot must also stay open (file-level reject, not per-slot).
    snap, verdict = apply_slotting(
        _snap(),
        _input(
            decisions=[
                SlotDecision(
                    panel_item="us_pelvis_afc",
                    analysis_name="УЗИ малого таза",
                    afc_present=False,
                ),
                SlotDecision(
                    panel_item="us_breast",
                    analysis_name="УЗИ молочных желёз",
                    afc_present=True,
                ),
            ],
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.MISSING_FOLLICLE_COUNT
    assert next(s for s in snap.slots if s.panel_item == "us_breast").filled is False


def test_only_the_duplicate_verdict_stamps_the_other_girl_on_the_trail() -> None:
    # `reject()` must stamp `duplicate_of` ONLY for REJECTED_DUPLICATE_FOREIGN.
    # Here the duplicate gate is BYPASSED (duplicate_of=None) while a *different*
    # reject verdict fires — the trail must carry no name. Pinning this keeps the
    # "named iff duplicate" invariant structural instead of gate-order-dependent.
    snap, verdict = apply_slotting(
        _snap(),
        _input(unreadable=True, duplicate_of=None),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.UNREADABLE
    assert snap.trail[-1].duplicate_of_contact_id is None
    assert snap.trail[-1].duplicate_of_name is None


# ---- lab-dob-cross-check: the DOB gate ------------------------------------


_PRINTED = date(1990, 1, 2)
_PASSPORT = date(1989, 11, 12)


def _mismatch() -> DobMismatch:
    return DobMismatch(printed=_PRINTED, passport=_PASSPORT)


def _one_decision() -> list[SlotDecision]:
    item = next(s.panel_item for s in _snap().slots)
    return [SlotDecision(panel_item=item, analysis_name="AMH")]


def test_a_dob_mismatch_is_rejected_with_its_own_verdict() -> None:
    snap, verdict = apply_slotting(
        _snap(),
        _input(decisions=_one_decision(), dob_mismatch=_mismatch()),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.REJECTED_WRONG_DOB
    assert all(not s.filled for s in snap.slots)
    assert snap.trail[-1].printed_dob == _PRINTED


def test_the_dob_gate_fires_before_not_in_panel() -> None:
    # The verdict must say WHY the file was refused. A NOT_IN_PANEL line on
    # another girl's form would send the lab hunting for a panel item that was
    # never missing.
    _snapshot, verdict = apply_slotting(
        _snap(),
        _input(in_panel=False, decisions=[], dob_mismatch=_mismatch()),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.REJECTED_WRONG_DOB


def test_the_dob_gate_fires_before_the_freshness_gate() -> None:
    # Same reason: whether ANOTHER girl's form is fresh is irrelevant, and a
    # REJECTED_OLD line would invite the lab to reprint it.
    _snapshot, verdict = apply_slotting(
        _snap(),
        _input(
            form_date=T - timedelta(days=60),
            decisions=_one_decision(),
            dob_mismatch=_mismatch(),
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.REJECTED_WRONG_DOB


def test_the_dob_gate_does_not_fire_when_the_name_did_not_match() -> None:
    # The name gate stays FIRST — the whole meaning of REJECTED_WRONG_DOB is
    # «the name DID match», so a foreign name must never wear this verdict.
    _snapshot, verdict = apply_slotting(
        _snap(),
        _input(name_match=False, dob_mismatch=_mismatch()),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.REJECTED_FOREIGN


@pytest.mark.parametrize(
    "kwargs",
    [
        {"unreadable": True},
        {"is_form": False},
        {"name_match": False},
        {"in_panel": False, "decisions": []},
        {"form_date": T - timedelta(days=60)},
        {},  # the ACCEPTED path
    ],
)
def test_printed_dob_is_stamped_iff_the_verdict_is_wrong_dob(
    kwargs: dict[str, object],
) -> None:
    """The `duplicate_of_*` invariant, applied to the new field: a trail row
    carries `printed_dob` ONLY under the verdict that means it. Otherwise a
    later gate hoisted above this one would persist e.g.
    `FileTrail(verdict=UNREADABLE, printed_dob=…)`, and a repaint would state a
    birthdate as the reason for a refusal that had nothing to do with one."""
    base: dict[str, object] = {"decisions": _one_decision()}
    base.update(kwargs)
    snap, verdict = apply_slotting(
        _snap(), _input(**base), today=T, operator_id=1, now=NOW
    )
    assert verdict is not FileVerdict.REJECTED_WRONG_DOB
    assert snap.trail[-1].printed_dob is None


@settings(max_examples=60)
@given(printed=st.dates(), passport=st.dates())
def test_any_dob_mismatch_rejects_and_appends_exactly_one_trail_entry(
    printed: date, passport: date
) -> None:
    """Composes with `test_apply_slotting_always_appends_exactly_one_trail_entry`:
    the new gate is an EARLY RETURN, and an early return is exactly where a
    «the file is never lost» invariant breaks."""
    snap, verdict = apply_slotting(
        _snap(),
        _input(
            decisions=_one_decision(),
            dob_mismatch=DobMismatch(printed=printed, passport=passport),
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.REJECTED_WRONG_DOB
    assert len(snap.trail) == 1
    assert snap.trail[-1].printed_dob == printed
