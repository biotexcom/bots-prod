"""lab-one §4.12 — the CODE matcher that replaced the intake operator.

The one unacceptable error is a false ACCEPT (another girl's analysis filed
into this girl's panel — invisible and irreversible). An unnecessary escalation
costs one brain sentence and is visible. Every case below is written from that
asymmetry.
"""

from __future__ import annotations

from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from apps.lab.features.board.panels import AFC_SLOT_ID
from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.services.slot_matcher import (
    MAX_TOKEN_EDITS,
    Escalation,
    EscalationReason,
    _edit_distance_within,
    match_perception,
)
from apps.lab.services.slotting import DobMismatch, SlottingInput
from libs.llm.engine.document_reader import DocumentFacts
from libs.vision.prompt import DocType

NAME = "Majidova Muslima Anvarovna"


def _snapshot(program: LabProgram = LabProgram.SURROGATE, name: str | None = NAME):  # type: ignore[no-untyped-def]
    return build_initial_snapshot(program, name)


def _facts(
    *,
    doc_type: str = DocType.ANALYSIS_FORM.value,
    patient_name: str = NAME,
    analyses: list[dict[str, object]] | None = None,
    parse_ok: bool = True,
    **extra: object,
) -> DocumentFacts:
    structured: dict[str, object] = {
        "patient_name": patient_name,
        "analyses": analyses if analyses is not None else [],
        **extra,
    }
    return DocumentFacts(doc_type=doc_type, structured=structured, parse_ok=parse_ok)


# -- rule 1: doc_type routing --------------------------------------------


@pytest.mark.parametrize(
    "doc_type",
    [
        DocType.PASSPORT,
        DocType.SELFIE,
        DocType.RECEIPT,
        DocType.SCREENSHOT,
        DocType.DOCUMENT,
        DocType.OTHER,
    ],
)
def test_a_non_analysis_escalates(doc_type: DocType) -> None:
    verdict = match_perception(_facts(doc_type=doc_type.value), _snapshot(), "document")
    assert isinstance(verdict, Escalation)
    assert verdict.reason is EscalationReason.NON_ANALYSIS


def test_unreadable_escalates_before_anything_else() -> None:
    verdict = match_perception(
        _facts(doc_type=DocType.UNREADABLE.value, patient_name=""),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, Escalation)
    assert verdict.reason is EscalationReason.UNREADABLE


def test_a_failed_parse_is_unreadable_whatever_the_doc_type_says() -> None:
    verdict = match_perception(_facts(parse_ok=False), _snapshot(), "document")
    assert isinstance(verdict, Escalation)
    assert verdict.reason is EscalationReason.UNREADABLE


def test_an_unknown_doc_type_token_escalates_rather_than_guesses() -> None:
    verdict = match_perception(_facts(doc_type="лабораторка"), _snapshot(), "document")
    assert isinstance(verdict, Escalation)
    assert verdict.reason is EscalationReason.UNREADABLE


# -- videos ----------------------------------------------------------------


def test_an_ultrasound_video_fills_its_organ_video_twin() -> None:
    # F2-56 evolved (owner 2026-08-09): no generic «Видео УЗИ» slot — the clip's
    # organ resolves to the zone's video twin AND its conclusion slot (2026-08-07).
    verdict = match_perception(
        _facts(doc_type=DocType.ULTRASOUND_VIDEO.value, organs=["малый таз"]),
        _snapshot(),
        "video",
    )
    assert isinstance(verdict, SlottingInput)
    assert verdict.is_ultrasound is True
    assert [d.panel_item for d in verdict.decisions] == [
        "us_video_pelvis",
        "us_pelvis",
    ]


def test_an_ultrasound_video_naming_no_organ_is_not_guessed_into_a_slot() -> None:
    verdict = match_perception(
        _facts(doc_type=DocType.ULTRASOUND_VIDEO.value), _snapshot(), "video"
    )
    assert isinstance(verdict, SlottingInput)
    assert verdict.is_ultrasound is True
    assert verdict.decisions == []
    assert verdict.in_panel is False  # → the brain-worded not-in-panel reply


def test_a_video_typed_anything_else_is_not_an_ultrasound() -> None:
    verdict = match_perception(
        _facts(doc_type=DocType.OTHER.value), _snapshot(), "video"
    )
    assert isinstance(verdict, SlottingInput)
    assert verdict.is_ultrasound is False
    assert verdict.decisions == []


# -- rule 2: whose file is this -------------------------------------------


def test_a_matching_name_passes() -> None:
    verdict = match_perception(
        _facts(analyses=[{"name": "ВИЧ (HIV)"}]), _snapshot(), "document"
    )
    assert isinstance(verdict, SlottingInput)
    assert verdict.name_match is True


def test_cyrillic_and_latin_spellings_of_one_name_match() -> None:
    verdict = match_perception(
        _facts(patient_name="Мажидова Муслима", analyses=[{"name": "ВИЧ"}]),
        _snapshot(name="Majidova Muslima"),
        "document",
    )
    assert isinstance(verdict, SlottingInput)


def test_one_letter_of_transliteration_slip_still_matches() -> None:
    verdict = match_perception(
        _facts(patient_name="Majidova Muslimа", analyses=[{"name": "ВИЧ"}]),
        _snapshot(name="Majidova Muslima"),
        "document",
    )
    assert isinstance(verdict, SlottingInput)


def test_a_different_person_is_unknown_whose() -> None:
    verdict = match_perception(
        _facts(patient_name="Karimova Dilnoza Baxtiyorovna"), _snapshot(), "document"
    )
    assert isinstance(verdict, Escalation)
    assert verdict.reason is EscalationReason.UNKNOWN_WHOSE


def test_only_the_surname_matching_is_DISPUTED_not_accepted() -> None:
    """Half the region shares a surname — one token is a coincidence, and a
    coincidence must never file a stranger's analysis."""
    verdict = match_perception(
        _facts(patient_name="Majidova Dilnoza"), _snapshot(), "document"
    )
    assert isinstance(verdict, Escalation)
    assert verdict.reason is EscalationReason.DISPUTED_MATCH


def test_an_empty_printed_name_is_unknown_whose() -> None:
    verdict = match_perception(_facts(patient_name=""), _snapshot(), "document")
    assert isinstance(verdict, Escalation)
    assert verdict.reason is EscalationReason.UNKNOWN_WHOSE


def test_a_girl_with_no_passport_name_yet_escalates() -> None:
    verdict = match_perception(_facts(), _snapshot(name=None), "document")
    assert isinstance(verdict, Escalation)
    assert verdict.reason is EscalationReason.UNKNOWN_WHOSE


# -- rule 3: which slot ----------------------------------------------------


@pytest.mark.parametrize(
    ("printed", "slot"),
    [
        ("ВИЧ (HIV)", "hiv"),
        ("Анализ на ВИЧ", "hiv"),
        ("Гепатит B", "hep_b"),
        ("HBsAg", "hep_b"),
        ("Общий анализ крови + СОЭ", "cbc_esr"),
        ("ОАК", "cbc_esr"),
        ("ТТГ (тиреотропный гормон)", "tsh"),
        ("Коагулограмма", "coagulogram"),
        ("ПЦР: хламидия", "pcr_chlamydia"),
        ("УЗИ щитовидной железы", "us_thyroid"),
        ("АЛТ", "alt"),
    ],
)
def test_printed_names_reach_their_slot(printed: str, slot: str) -> None:
    verdict = match_perception(
        _facts(analyses=[{"name": printed}]), _snapshot(), "document"
    )
    assert isinstance(verdict, SlottingInput), verdict
    assert [d.panel_item for d in verdict.decisions] == [slot]


def test_one_file_may_fill_several_slots() -> None:
    verdict = match_perception(
        _facts(analyses=[{"name": "ВИЧ"}, {"name": "Гепатит C"}, {"name": "Сифилис"}]),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, SlottingInput)
    assert sorted(d.panel_item for d in verdict.decisions) == [
        "hep_c",
        "hiv",
        "syphilis",
    ]


def test_an_analysis_not_on_her_list_is_a_certain_rejection() -> None:
    """`in_panel=False` is the shipped «not in her list» line — a rejection the
    CODE can state, so it never reaches the brain (D10)."""
    verdict = match_perception(
        _facts(analyses=[{"name": "Спермограмма"}]), _snapshot(), "document"
    )
    assert isinstance(verdict, SlottingInput)
    assert verdict.in_panel is False
    assert verdict.decisions == []


def test_her_panel_only_a_donor_never_gets_a_surrogate_only_slot() -> None:
    verdict = match_perception(
        _facts(analyses=[{"name": "ПЦР: хламидия"}]),
        _snapshot(LabProgram.DONOR),
        "document",
    )
    assert isinstance(verdict, SlottingInput)
    assert verdict.in_panel is False


def test_a_true_two_slot_dispute_goes_to_the_brain_not_a_guess() -> None:
    # Fix (owner 2026-08-10): a REAL dispute (two long matches) is no longer an
    # instant room question — it rides out as an unresolved row for the brain
    # to decide by meaning (the same hybrid door the rows use).
    verdict = match_perception(
        _facts(analyses=[{"name": "Общий анализ крови + СОЭ и общий анализ мочи"}]),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, SlottingInput)
    assert len(verdict.unresolved_rows) == 1
    assert verdict.unresolved_rows[0].why.startswith("ambiguous:")


def test_a_full_cell_name_beats_an_incidental_fragment() -> None:
    # The live PAP case (2026-08-10): «Цитология шейки матки» is the PAP cell's
    # own printed name; the 4-letter «матк» stem of the pelvic УЗИ must not
    # force a question — the file lands silently.
    verdict = match_perception(
        _facts(analyses=[{"name": "Цитология шейки матки"}]),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, SlottingInput)
    assert [d.panel_item for d in verdict.decisions] == ["pap_smear"]
    assert verdict.unresolved_rows == []


# -- what rides along ------------------------------------------------------


def test_the_form_date_and_finding_ride_the_verdict() -> None:
    verdict = match_perception(
        _facts(
            analyses=[{"name": "ВИЧ"}],
            form_date="2026-07-30",
            names_pathology="yes",
            conclusion_text="в пределах нормы",
        ),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, SlottingInput)
    assert verdict.form_date is not None
    assert verdict.form_date.isoformat() == "2026-07-30"
    assert verdict.decisions[0].has_finding is True
    assert verdict.decisions[0].conclusion == "в пределах нормы"


def test_an_unparseable_form_date_is_absent_not_invented() -> None:
    verdict = match_perception(
        _facts(analyses=[{"name": "ВИЧ"}], form_date="30 июля"), _snapshot(), "document"
    )
    assert isinstance(verdict, SlottingInput)
    assert verdict.form_date is None


def test_seen_description_is_facts_not_voice() -> None:
    verdict = match_perception(
        _facts(analyses=[{"name": "ВИЧ"}]), _snapshot(), "document"
    )
    assert isinstance(verdict, SlottingInput)
    assert "analysis_form" in verdict.seen_description
    assert NAME in verdict.seen_description


def test_the_eye_may_nest_its_reading_under_fields() -> None:
    """A model that answers in the MANAGER contract's shape must not read as an
    empty form — that would silently escalate every file."""
    facts = DocumentFacts(
        doc_type=DocType.ANALYSIS_FORM.value,
        fields={"patient_name": NAME},
        structured={"analyses": [{"name": "ВИЧ"}]},
        parse_ok=True,
    )
    verdict = match_perception(facts, _snapshot(), "document")
    assert isinstance(verdict, SlottingInput)
    assert [d.panel_item for d in verdict.decisions] == ["hiv"]


# -- the property that matters ---------------------------------------------


@given(
    printed_name=st.text(max_size=40),
    analysis_name=st.text(max_size=40),
    doc_type=st.sampled_from([m.value for m in DocType]),
)
def test_the_matcher_never_invents_a_slot(
    printed_name: str, analysis_name: str, doc_type: str
) -> None:
    """For ANY reading, the verdict is either an escalation or a SlottingInput
    whose every slot exists in her snapshot. Inventing a slot id would write a
    fill nobody can see."""
    snapshot = _snapshot()
    known = {slot.panel_item for slot in snapshot.slots}
    verdict = match_perception(
        _facts(
            doc_type=doc_type,
            patient_name=printed_name,
            analyses=[{"name": analysis_name}],
        ),
        snapshot,
        "document",
    )
    if isinstance(verdict, SlottingInput):
        assert {d.panel_item for d in verdict.decisions} <= known


@given(left=st.text(max_size=8), right=st.text(max_size=8))
def test_edit_distance_gate_agrees_with_true_levenshtein(left: str, right: str) -> None:
    """`_edit_distance_within(l, r, 1)` must equal `levenshtein(l, r) <= 1`.

    The name gate's whole tolerance rides this predicate: too loose lets a
    DIFFERENT name through (the one unacceptable error), too tight escalates
    every transliteration slip. Pinned against a full Wagner-Fischer table so
    the bounded shortcut can never drift from real edit distance."""
    prev = list(range(len(right) + 1))
    for i, a in enumerate(left, 1):
        cur = [i]
        for j, b in enumerate(right, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a != b)))
        prev = cur
    within = _edit_distance_within(left, right, MAX_TOKEN_EDITS)
    assert within == (prev[-1] <= MAX_TOKEN_EDITS)


def test_the_printed_rows_reach_the_slot() -> None:
    """lab-one §4.13: the eye supplies the table rows the operator used to type.
    Without them the accordion is empty AND the deviations fold sees nothing —
    every collection would then ask for an all-normal summary."""
    verdict = match_perception(
        _facts(
            analyses=[
                {
                    "name": "ВИЧ",
                    "rows": [
                        {
                            "name": "HIV Ag/Ab",
                            "value": "отрицательно",
                            "unit": "",
                            "reference": "отрицательно",
                            "flag": "normal",
                        }
                    ],
                }
            ]
        ),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, SlottingInput)
    (param,) = verdict.decisions[0].parameters
    assert param.name == "HIV Ag/Ab"
    assert param.value == "отрицательно"


def test_an_advisory_flag_the_code_does_not_know_falls_back() -> None:
    """The incoming `flag` is ADVISORY — an unknown value must not persist."""
    verdict = match_perception(
        _facts(analyses=[{"name": "ВИЧ", "rows": [{"name": "x", "flag": "критично"}]}]),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, SlottingInput)
    assert verdict.decisions[0].parameters[0].flag == "normal"


# -- the two ф3 seatbelts the matcher must keep alive (T15b) ---------------
#
# Both were live BEFORE lab-one and both are invisible from below: the shipped
# tests for them call `record()` / `apply_slotting` directly, so they stayed
# green while the matcher — the only remaining road to those gates — stopped
# supplying the field they key on. These two tests enter at the seam instead.


def test_a_donor_pelvic_form_without_a_follicle_count_keeps_the_afc_seatbelt() -> None:
    """ф3 §4.5: the eye reports `afc_counts_present`, and the matcher MUST carry
    it into the decision — `SlotDecision.afc_present` defaults True, so a matcher
    that drops the field silently disarms `MISSING_FOLLICLE_COUNT` and closes the
    slot as if the count were there."""
    verdict = match_perception(
        _facts(
            analyses=[{"name": "УЗИ малого таза с подсчётом антральных фолликулов"}],
            afc_counts_present="no",
        ),
        _snapshot(LabProgram.DONOR),
        "document",
    )

    assert isinstance(verdict, SlottingInput)
    (decision,) = verdict.decisions
    assert decision.panel_item == AFC_SLOT_ID
    assert decision.afc_present is False


def test_a_present_follicle_count_leaves_the_slot_fillable() -> None:
    verdict = match_perception(
        _facts(
            analyses=[{"name": "УЗИ малого таза с подсчётом антральных фолликулов"}],
            afc_counts_present="yes",
        ),
        _snapshot(LabProgram.DONOR),
        "document",
    )

    assert isinstance(verdict, SlottingInput)
    assert verdict.decisions[0].afc_present is True


def test_a_blood_group_form_carries_its_printed_group_out_of_the_matcher() -> None:
    """ф3 blood hook: `record()` fires `blood_type_verified` only when it is GIVEN
    a group. The eye reads it off the form; the matcher is the only thing that can
    hand it on, so a matcher that drops it stops the lab verifying
    `contacts.blood_type` at all — with nothing going red."""
    verdict = match_perception(
        _facts(
            analyses=[{"name": "Группа крови и резус-фактор"}],
            blood_group="O(I) Rh+",
        ),
        _snapshot(),
        "document",
    )

    assert isinstance(verdict, SlottingInput)
    assert verdict.blood_group == "O(I) Rh+"


def test_no_printed_group_means_no_claim() -> None:
    verdict = match_perception(
        _facts(analyses=[{"name": "Группа крови и резус-фактор"}]),
        _snapshot(),
        "document",
    )

    assert isinstance(verdict, SlottingInput)
    assert verdict.blood_group is None


# -- lab-dob-cross-check: the DOB cascade ---------------------------------

_PASSPORT_DOB = date(1989, 11, 12)


def _hiv() -> list[dict[str, object]]:
    return [{"name": "ВИЧ"}]


def test_a_matching_printed_birthdate_passes_and_sets_no_mismatch() -> None:
    verdict = match_perception(
        _facts(analyses=_hiv(), patient_date_of_birth="1989-11-12"),
        _snapshot(),
        "document",
        passport_dob=_PASSPORT_DOB,
    )

    assert isinstance(verdict, SlottingInput)
    assert verdict.dob_mismatch is None
    assert verdict.decisions  # the ordinary filled input


def test_a_differing_birthdate_sets_the_mismatch_and_empties_the_decisions() -> None:
    verdict = match_perception(
        _facts(analyses=_hiv(), patient_date_of_birth="1990-01-02"),
        _snapshot(),
        "document",
        passport_dob=_PASSPORT_DOB,
    )

    assert isinstance(verdict, SlottingInput)
    assert verdict.dob_mismatch == DobMismatch(
        printed=date(1990, 1, 2), passport=_PASSPORT_DOB
    )
    # The rulebook refuses before any slot claim matters, so claiming one here
    # would only be a fact nobody may act on.
    assert verdict.decisions == []
    assert verdict.in_panel is False


@pytest.mark.parametrize(
    "printed",
    [
        "",
        "   ",
        "not-a-date",
        "12.11.1989",  # not ISO — the eye's contract says it must be
        "1989",  # year-only is «no date», never a partial credit
    ],
)
def test_no_printed_birthdate_behaves_exactly_as_today(printed: str) -> None:
    verdict = match_perception(
        _facts(analyses=_hiv(), patient_date_of_birth=printed),
        _snapshot(),
        "document",
        passport_dob=_PASSPORT_DOB,
    )

    assert isinstance(verdict, SlottingInput)
    assert verdict.dob_mismatch is None
    assert verdict.decisions


def test_an_absent_birthdate_key_behaves_exactly_as_today() -> None:
    verdict = match_perception(
        _facts(analyses=_hiv()), _snapshot(), "document", passport_dob=_PASSPORT_DOB
    )

    assert isinstance(verdict, SlottingInput)
    assert verdict.dob_mismatch is None


def test_an_iso_datetime_is_read_as_its_date() -> None:
    # The eye returns ISO by contract; the shipped `_parse_form_date` takes the
    # first 10 characters, so a timestamp is a DATE and not garbage.
    verdict = match_perception(
        _facts(analyses=_hiv(), patient_date_of_birth="1989-11-12T00:00:00"),
        _snapshot(),
        "document",
        passport_dob=_PASSPORT_DOB,
    )

    assert isinstance(verdict, SlottingInput)
    assert verdict.dob_mismatch is None


def test_a_mismatching_iso_datetime_still_refuses() -> None:
    # Only a MISMATCHING timestamp can tell parse-success from parse-failure:
    # the matching one above yields «slots, no mismatch» either way, because a
    # failed parse falls back to the name-only rule — so this is the test that
    # actually proves the timestamp was READ as its date rather than dropped
    # as garbage (a Post-work mutation of `_parse_form_date` survived without it).
    verdict = match_perception(
        _facts(analyses=_hiv(), patient_date_of_birth="1990-01-02T00:00:00"),
        _snapshot(),
        "document",
        passport_dob=_PASSPORT_DOB,
    )

    assert isinstance(verdict, SlottingInput)
    assert verdict.dob_mismatch == DobMismatch(
        printed=date(1990, 1, 2), passport=_PASSPORT_DOB
    )


def test_no_passport_birthdate_falls_back_to_the_name_rule() -> None:
    verdict = match_perception(
        _facts(analyses=_hiv(), patient_date_of_birth="1990-01-02"),
        _snapshot(),
        "document",
        passport_dob=None,
    )

    assert isinstance(verdict, SlottingInput)
    assert verdict.dob_mismatch is None


def test_the_old_three_argument_call_is_still_valid() -> None:
    # ~30 shipped call sites pass three positional arguments; the new parameters
    # are keyword-only WITH defaults precisely so none of them has to change.
    verdict = match_perception(_facts(analyses=_hiv()), _snapshot(), "document")

    assert isinstance(verdict, SlottingInput)
    assert verdict.dob_mismatch is None


def test_the_video_arm_ignores_the_birthdate() -> None:
    # A clip prints nothing; the video arm decides on doc_type alone.
    verdict = match_perception(
        _facts(
            doc_type=DocType.ULTRASOUND_VIDEO.value,
            patient_date_of_birth="1990-01-02",
        ),
        _snapshot(),
        "video",
        passport_dob=_PASSPORT_DOB,
    )

    assert isinstance(verdict, SlottingInput)
    assert verdict.dob_mismatch is None
    assert verdict.is_ultrasound is True


def test_a_failed_name_gate_is_never_rescued_by_a_matching_birthdate() -> None:
    # design §7: a matching DOB never RESCUES a failed name gate. The belt is a
    # SECOND signature, never a substitute for the first.
    verdict = match_perception(
        _facts(
            patient_name="Karimova Aziza",
            analyses=_hiv(),
            patient_date_of_birth="1989-11-12",
        ),
        _snapshot(),
        "document",
        passport_dob=_PASSPORT_DOB,
    )

    assert isinstance(verdict, Escalation)
    assert verdict.reason is EscalationReason.UNKNOWN_WHOSE


# -- lab-dob-cross-check: the ARRIVED-sibling belt -------------------------

# The belt's cases need a passport name and a sibling name that sit INSIDE the
# one-edit band of each other — the exact shape the phase exists for.
TWIN = "Endirbayeva Muslima"
SIBLING = "Enderbayeva Muslima"


def _twin_snapshot(**update: object):  # type: ignore[no-untyped-def]
    snapshot = _snapshot(name=TWIN)
    return snapshot.model_copy(update=update) if update else snapshot


def _twin_facts(patient_date_of_birth: str = "") -> DocumentFacts:
    # An empty string is what «the form printed no birthdate» looks like to the
    # matcher, so the default IS the belt's own case.
    return _facts(
        patient_name=TWIN,
        analyses=_hiv(),
        patient_date_of_birth=patient_date_of_birth,
    )


def test_an_undated_form_whose_name_also_fits_an_arrived_sibling_escalates() -> None:
    verdict = match_perception(
        _twin_facts(),
        _twin_snapshot(),
        "document",
        arrived_sibling_names=[SIBLING],
    )

    assert isinstance(verdict, Escalation)
    assert verdict.reason is EscalationReason.DISPUTED_MATCH
    assert SIBLING in verdict.detail
    # Structural, not only prose (Post-work finding): the service stashes and
    # clears exactly this name, so it must ride the verdict as data.
    assert verdict.sibling == SIBLING


def test_a_single_token_sibling_name_does_not_falsely_arm_the_belt() -> None:
    """Post-work mutation probe: the belt re-runs `_name_escalation` with the
    SIBLING as the printed side and the FILE's tokens as the passport side —
    so the pressure-valve length gate reads the FILE's token count. A sibling
    recorded as a bare surname (a real data-entry shape) shares one token but
    must NOT arm the belt; the «intuitive» argument swap would interrogate the
    worker on every such file."""
    verdict = match_perception(
        _facts(patient_name="Karimova Aziza", analyses=_hiv()),
        _snapshot(name="Karimova Aziza"),
        "document",
        arrived_sibling_names=["Karimova"],
    )

    assert isinstance(verdict, SlottingInput)


def test_the_belt_is_quiet_when_no_sibling_name_fits() -> None:
    verdict = match_perception(
        _twin_facts(),
        _twin_snapshot(),
        "document",
        arrived_sibling_names=["Karimova Aziza"],
    )

    assert isinstance(verdict, SlottingInput)


def test_the_belt_is_skipped_when_the_birthdate_already_separated_them() -> None:
    # The date already did the separating; escalating here would be a false
    # alarm about what is only a name typo.
    verdict = match_perception(
        _twin_facts(patient_date_of_birth="1989-11-12"),
        _twin_snapshot(),
        "document",
        passport_dob=_PASSPORT_DOB,
        arrived_sibling_names=[SIBLING],
    )

    assert isinstance(verdict, SlottingInput)
    assert verdict.dob_mismatch is None
    assert verdict.decisions


def test_the_belt_is_skipped_when_the_birthdate_differed() -> None:
    # The code DECIDED — it does not also ask.
    verdict = match_perception(
        _twin_facts(patient_date_of_birth="1990-01-02"),
        _twin_snapshot(),
        "document",
        passport_dob=_PASSPORT_DOB,
        arrived_sibling_names=[SIBLING],
    )

    assert isinstance(verdict, SlottingInput)
    assert verdict.dob_mismatch is not None


def test_the_belt_uses_the_same_name_gate_as_the_file_itself() -> None:
    """Re-running `_name_escalation` — rather than a parallel comparison — is
    what makes the belt and the gate incapable of disagreeing about what
    «matches» means."""
    one_edit = match_perception(
        _twin_facts(), _twin_snapshot(), "document", arrived_sibling_names=[SIBLING]
    )
    assert isinstance(one_edit, Escalation)

    far_away = match_perception(
        _twin_facts(),
        _twin_snapshot(),
        "document",
        arrived_sibling_names=["Karimova Dilnoza"],
    )
    assert isinstance(far_away, SlottingInput)


def test_a_cleared_sibling_does_not_re_arm_the_belt() -> None:
    verdict = match_perception(
        _twin_facts(),
        _twin_snapshot(mixup_cleared_names=(SIBLING,)),
        "document",
        arrived_sibling_names=[SIBLING],
    )

    assert isinstance(verdict, SlottingInput)


def test_a_cleared_sibling_is_recognized_across_case_and_script() -> None:
    # The cleared-set membership goes through `_normalize` on BOTH sides — a
    # casing (or Cyrillic/Latin) drift between the stashed answer and a later
    # `arrived_sibling_names` read must not re-ask the settled question.
    # (Post-work mutation probe: dropping the normalization survived the
    # byte-identical fixtures.)
    verdict = match_perception(
        _twin_facts(),
        _twin_snapshot(mixup_cleared_names=(SIBLING.upper(),)),
        "document",
        arrived_sibling_names=[SIBLING],
    )

    assert isinstance(verdict, SlottingInput)


def test_a_new_sibling_not_covered_by_the_answer_re_arms_the_belt_once() -> None:
    verdict = match_perception(
        _twin_facts(),
        _twin_snapshot(mixup_cleared_names=(SIBLING,)),
        "document",
        arrived_sibling_names=[SIBLING, "Endorbayeva Muslima"],
    )

    assert isinstance(verdict, Escalation)
    assert "Endorbayeva Muslima" in verdict.detail


def test_disarm_sibling_belt_skips_the_belt_but_not_the_dob_gate() -> None:
    # The human's word replaces the MISSING second signature — never a present
    # one. A disarmed run that meets a differing printed date still refuses.
    verdict = match_perception(
        _twin_facts(patient_date_of_birth="1990-01-02"),
        _twin_snapshot(),
        "document",
        passport_dob=_PASSPORT_DOB,
        arrived_sibling_names=[SIBLING],
        disarm_sibling_belt=True,
    )

    assert isinstance(verdict, SlottingInput)
    assert verdict.dob_mismatch is not None


def test_a_disarmed_undated_form_slots_normally() -> None:
    verdict = match_perception(
        _twin_facts(),
        _twin_snapshot(),
        "document",
        arrived_sibling_names=[SIBLING],
        disarm_sibling_belt=True,
    )

    assert isinstance(verdict, SlottingInput)
    assert verdict.decisions


def test_the_first_matching_sibling_wins_deterministically() -> None:
    # `arrived_sibling_names` arrives ORDER BY o.id; the belt reports the FIRST
    # hit, so the reported sibling must follow that order — not a set's
    # iteration order and not the planner's choice.
    verdict = match_perception(
        _twin_facts(),
        _twin_snapshot(),
        "document",
        arrived_sibling_names=[SIBLING, "Endkrbayeva Muslima"],
    )

    assert isinstance(verdict, Escalation)
    assert SIBLING in verdict.detail


# -- owner 2026-08-07: anketa · per-organ ultrasound · honest empty read ---


def test_an_anketa_closes_the_anketa_slot() -> None:
    # Until the eye learned the word, anketa pages bounced as «not in panel».
    verdict = match_perception(_facts(doc_type="anketa"), _snapshot(), "photo")
    assert isinstance(verdict, SlottingInput)
    assert [d.panel_item for d in verdict.decisions] == ["anketa"]
    assert verdict.in_panel is True
    assert verdict.form_date is None  # an anketa has no freshness gate


def test_an_anketa_carries_its_page_shape_and_printed_number() -> None:
    # Owner 2026-08-17: the eye stamps each sheet's shape + printed page number;
    # the matcher rides them into the SlottingInput so the journal (and later
    # the doctor delivery order) knows the TRUE page order. A digit-string
    # number is normalised to int; garbage becomes None, never a crash.
    verdict = match_perception(
        _facts(doc_type="anketa", anketa_page_kind="question", anketa_page_no="3"),
        _snapshot(),
        "photo",
    )
    assert isinstance(verdict, SlottingInput)
    assert verdict.anketa_page_kind == "question"
    assert verdict.anketa_page_no == 3

    unnumbered = match_perception(
        _facts(doc_type="anketa", anketa_page_kind="Header", anketa_page_no="p. 2"),
        _snapshot(),
        "photo",
    )
    assert isinstance(unnumbered, SlottingInput)
    assert unnumbered.anketa_page_kind == "header"  # casefolded
    assert unnumbered.anketa_page_no is None


def test_a_nameless_anketa_page_still_passes() -> None:
    # Page 2+ of a pack prints no name — no evidence against her on it.
    verdict = match_perception(
        _facts(doc_type="anketa", patient_name=""), _snapshot(), "photo"
    )
    assert isinstance(verdict, SlottingInput)
    assert verdict.in_panel is True


def test_a_strangers_anketa_bounces_to_the_brain() -> None:
    verdict = match_perception(
        _facts(doc_type="anketa", patient_name="MASHIROVA LYUDMILA"),
        _snapshot(),
        "photo",
    )
    assert isinstance(verdict, Escalation)
    assert verdict.reason is EscalationReason.UNKNOWN_WHOSE


def test_one_combined_video_fills_every_named_organ_slot() -> None:
    # Labs differ: five per-organ clips OR one combined sweep — the eye names
    # every organ either way and each closes its own us_* slot.
    verdict = match_perception(
        _facts(
            doc_type=DocType.ULTRASOUND_VIDEO.value,
            organs=["малый таз", "почки", "щитовидная железа"],
        ),
        _snapshot(),
        "video",
    )
    assert isinstance(verdict, SlottingInput)
    items = {d.panel_item for d in verdict.decisions}
    assert items == {
        "us_video_pelvis",
        "us_pelvis",
        "us_video_kidneys_bladder",
        "us_kidneys_bladder",
        "us_video_thyroid",
        "us_thyroid",
    }


def test_an_english_organ_name_matches_too() -> None:
    verdict = match_perception(
        _facts(doc_type=DocType.ULTRASOUND_VIDEO.value, organs=["thyroid"]),
        _snapshot(),
        "video",
    )
    assert isinstance(verdict, SlottingInput)
    assert "us_thyroid" in [d.panel_item for d in verdict.decisions]


def test_an_ultrasound_conclusion_fills_its_organ_slot() -> None:
    verdict = match_perception(
        _facts(doc_type=DocType.CONCLUSION.value, organs=["молочные железы"]),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, SlottingInput)
    assert "us_breast" in [d.panel_item for d in verdict.decisions]


def test_a_zero_row_read_escalates_instead_of_lying() -> None:
    # Live 2026-08-07: the eye said «analysis_form», read NOTHING out of it,
    # and the girl's anketa bounced as «not in her list». Nothing was looked
    # up — «not in panel» was a lie; the brain says a human sentence instead.
    verdict = match_perception(_facts(analyses=[]), _snapshot(), "photo")
    assert isinstance(verdict, Escalation)
    assert verdict.reason is EscalationReason.UNREADABLE


def test_a_real_form_with_unknown_analyses_still_rejects_not_in_panel() -> None:
    # The HONEST half stays: rows WERE read and none is on her list.
    verdict = match_perception(
        _facts(analyses=[{"name": "Витамин D"}]), _snapshot(), "document"
    )
    assert isinstance(verdict, SlottingInput)
    assert verdict.in_panel is False and verdict.decisions == []


# -- owner 2026-08-09 (live acceptance): the three universal cures ----------


def test_a_composite_form_lands_by_its_rows_when_the_title_matches_nothing() -> None:
    # «Биохимические анализы» is no panel item, but its ROWS are: АЛТ, АСТ,
    # общий билирубин each close their own slot (the row-level arm).
    verdict = match_perception(
        _facts(
            analyses=[
                {
                    "name": "БИОХИМИЧЕСКИЕ АНАЛИЗЫ",
                    "rows": [
                        {"name": "АЛТ", "value": "12", "unit": "U/l"},
                        {"name": "АСТ", "value": "15", "unit": "U/l"},
                        {"name": "Общий билирубин", "value": "9", "unit": "µmol/l"},
                    ],
                }
            ],
        ),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, SlottingInput)
    assert verdict.in_panel
    assert {d.panel_item for d in verdict.decisions} == {
        "alt",
        "ast",
        "total_bilirubin",
    }
    alt = next(d for d in verdict.decisions if d.panel_item == "alt")
    assert [p.name for p in alt.parameters] == ["АЛТ"]


def test_a_matched_title_still_wins_over_the_row_arm() -> None:
    # The name arm is first: a form titled with a panel item carries its whole
    # row table into that ONE slot — rows are not re-scattered.
    verdict = match_perception(
        _facts(
            analyses=[
                {
                    "name": "Коагулограмма",
                    "rows": [{"name": "АЛТ", "value": "12", "unit": "U/l"}],
                }
            ],
        ),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, SlottingInput)
    assert [d.panel_item for d in verdict.decisions] == ["coagulogram"]


def test_a_uterus_conclusion_lands_in_the_pelvic_slot() -> None:
    # «УЗИ матки» — the organ dictionary maps uterus-family words to us_pelvis.
    verdict = match_perception(
        _facts(
            doc_type=DocType.CONCLUSION.value,
            organs=["матка"],
            conclusion_text="б/о",
        ),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, SlottingInput)
    assert [d.panel_item for d in verdict.decisions] == ["us_pelvis"]


def test_an_anketa_with_her_birthdate_beats_a_handwriting_name_guess() -> None:
    # The eye deciphered her cursive as a stranger («Ашурбекова») — but the
    # sheet's printed birthdate IS hers, so the page is hers: no escalation.
    from datetime import date as _date

    verdict = match_perception(
        _facts(
            doc_type=DocType.ANKETA.value,
            patient_name="Ашурбекова О.",
            patient_date_of_birth="2002-10-12",
        ),
        _snapshot(),
        "document",
        passport_dob=_date(2002, 10, 12),
    )
    assert isinstance(verdict, SlottingInput)
    assert verdict.name_match
    assert [d.panel_item for d in verdict.decisions] == ["anketa"]


def test_an_anketa_with_a_stranger_name_and_no_dob_still_bounces() -> None:
    # No digits to save it → the name gate stands (a genuinely foreign anketa
    # must still reach the brain).
    verdict = match_perception(
        _facts(
            doc_type=DocType.ANKETA.value,
            patient_name="Ашурбекова О.",
        ),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, Escalation)


# -- owner 2026-08-09 (second round): the identity ladder --------------------


def test_a_partial_confidence_handwriting_name_never_bounces_her_anketa() -> None:
    # The eye deciphered her cursive as a stranger but GRADED it partial —
    # a non-clear name is no identity signal, the page lands as hers.
    verdict = match_perception(
        _facts(
            doc_type=DocType.ANKETA.value,
            patient_name="Ашурбекова О.",
            patient_name_confidence="partial",
        ),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, SlottingInput)
    assert [d.panel_item for d in verdict.decisions] == ["anketa"]


def test_a_clear_stranger_name_still_bounces_the_anketa() -> None:
    # The ladder demotes only UNSURE names — a clearly printed stranger's name
    # is still the foreign gate's business.
    verdict = match_perception(
        _facts(
            doc_type=DocType.ANKETA.value,
            patient_name="Ашурбекова Олима",
            patient_name_confidence="clear",
        ),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, Escalation)


def test_an_absent_confidence_grade_counts_as_clear() -> None:
    # Legacy readings (no grade field) keep today's behaviour: the printed
    # stranger name escalates.
    verdict = match_perception(
        _facts(doc_type=DocType.ANKETA.value, patient_name="Ашурбекова Олима"),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, Escalation)


def test_anketa_pages_count_up_and_the_row_label_shows_it() -> None:
    # Owner 2026-08-09: the anketa row carries a live page counter — plain,
    # no parentheses («Анкета 2 файла» / «Anketa 2 fayl»).
    from datetime import UTC, datetime
    from datetime import date as _date

    from apps.lab.features.board.intake_render import checklist_groups
    from apps.lab.services.slotting import SlotDecision, apply_slotting
    from libs.core.i18n import _lang_var

    snap = _snapshot()
    now = datetime(2026, 8, 9, tzinfo=UTC)
    for i, fid in enumerate(("page1", "page2", "page3")):
        inp = SlottingInput(
            file_id=fid,
            name_match=True,
            is_form=True,
            in_panel=True,
            form_date=None,
            decisions=[SlotDecision(panel_item="anketa", analysis_name="Anketa")],
            seen_description="anketa",
        )
        snap, verdict = apply_slotting(
            snap, inp, today=_date(2026, 8, 9), operator_id=1, now=now
        )
        assert verdict.value == "accepted", (i, verdict)
    anketa = next(s for s in snap.slots if s.panel_item == "anketa")
    assert anketa.file_count == 3
    token = _lang_var.set("uz")
    try:
        groups = checklist_groups(snap)
    finally:
        _lang_var.reset(token)
    anketa_rows = groups[-1][1]
    assert anketa_rows[0][0].endswith("3 fayl")
    assert "(" not in anketa_rows[0][0]  # plain, no parentheses


# ---- fix 1 (owner 2026-08-09): same-cell quiet merge -----------------------


def test_two_blocks_of_one_analysis_merge_into_one_decision() -> None:
    """A TORCH form prints Toxoplasma IgG and IgM as SEPARATE blocks; her list
    has ONE «Токсоплазма IgG/IgM» cell — both blocks land in one decision with
    ALL values (before the fix the second block no-opped and its values were
    never stored)."""
    verdict = match_perception(
        _facts(
            analyses=[
                {
                    "name": "Toxoplasma IgG",
                    "rows": [{"name": "Toxoplasma IgG", "value": "0.1"}],
                },
                {
                    "name": "Toxoplasma IgM",
                    "rows": [{"name": "Toxoplasma IgM", "value": "0.2"}],
                },
            ]
        ),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, SlottingInput)
    assert [d.panel_item for d in verdict.decisions] == ["toxoplasma"]
    values = sorted(p.value for p in verdict.decisions[0].parameters)
    assert values == ["0.1", "0.2"]


def test_merge_never_crosses_cells() -> None:
    """Different analyses keep their own cells — the merge is strictly
    same-cell, so a biochem form still fills alt AND ast separately."""
    verdict = match_perception(
        _facts(
            analyses=[
                {
                    "name": "БИОХИМИЧЕСКИЕ АНАЛИЗЫ",
                    "rows": [
                        {"name": "АЛТ", "value": "24"},
                        {"name": "АСТ", "value": "22"},
                    ],
                }
            ]
        ),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, SlottingInput)
    assert sorted(d.panel_item for d in verdict.decisions) == ["alt", "ast"]


# ---- the funnel (owner 2026-08-17): rowless conclusions ride to the brain --


def test_a_rowless_conclusion_with_text_becomes_an_unresolved_item() -> None:
    # The live cytology case (2026-08-11): the eye read a DESCRIPTIVE document
    # — zero table rows, real conclusion text. That text is ONE unresolved item
    # for the brain, never an instant «unreadable» dead end.
    verdict = match_perception(
        _facts(
            doc_type=DocType.CONCLUSION.value,
            analyses=[],
            conclusion_text=(
                "Результат цитологического исследования: атипичных клеток "
                "не обнаружено. Заключение: NILM."
            ),
        ),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, SlottingInput)
    assert verdict.decisions == []
    assert len(verdict.unresolved_rows) == 1
    item = verdict.unresolved_rows[0]
    assert item.why == "no_rows"
    assert "цитологического" in item.name
    assert item.conclusion is not None and "NILM" in item.conclusion


def test_a_rowless_conclusion_with_no_text_stays_unreadable() -> None:
    verdict = match_perception(
        _facts(doc_type=DocType.CONCLUSION.value, analyses=[]),
        _snapshot(),
        "document",
    )
    assert isinstance(verdict, Escalation)
    assert verdict.reason is EscalationReason.UNREADABLE
