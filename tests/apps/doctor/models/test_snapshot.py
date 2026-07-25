"""DoctorCaseSnapshot helpers — append-only file ordinals + tolerant parse."""

from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from apps.doctor.models.enums import RoundKind
from apps.doctor.models.snapshot import (
    CaseRound,
    DoctorCaseSnapshot,
    FileRefEntry,
    next_file_no,
    round_for_send,
)


def _round(no: int, send_id: int, file_nos: list[int]) -> CaseRound:
    return CaseRound(
        no=no,
        kind=RoundKind.PRIMARY,
        send_id=send_id,
        file_refs=[
            FileRefEntry(file_no=n, file_id=f"f{n}", kind="document") for n in file_nos
        ],
    )


def test_next_file_no_empty_snapshot_starts_at_one() -> None:
    assert next_file_no(DoctorCaseSnapshot()) == 1


def test_next_file_no_is_append_only_across_rounds() -> None:
    snap = DoctorCaseSnapshot(
        rounds=[_round(1, 10, [1, 2]), _round(2, 11, [3])],
    )
    assert next_file_no(snap) == 4


def test_snapshot_parses_empty_dict_via_defaults() -> None:
    # database.md §20 — old rows (bare '{}') must parse through defaults.
    snap = DoctorCaseSnapshot.model_validate({})
    assert snap.version == 1
    assert snap.rounds == []
    assert snap.pinned_message_ids == []


def test_round_for_send_finds_and_misses() -> None:
    snap = DoctorCaseSnapshot(rounds=[_round(1, 10, [1]), _round(2, 11, [2])])
    found = round_for_send(snap, 11)
    assert found is not None and found.no == 2
    assert round_for_send(snap, 99) is None


def test_a_duplicate_file_no_is_refused_across_rounds() -> None:
    """Grill-3: the ordinal is the file's identity for the life of the case, and
    the doctor cites it as verdict evidence (`evidence_file_nos`). A duplicate
    would point his verdict at the wrong analysis, so the snapshot itself must
    refuse to exist — a concurrent CAS merge is how it could otherwise happen."""
    with pytest.raises(ValidationError, match="file_no must be unique"):
        DoctorCaseSnapshot(rounds=[_round(1, 10, [1, 2]), _round(2, 11, [2, 3])])


def test_a_duplicate_file_no_inside_one_round_is_refused() -> None:
    with pytest.raises(ValidationError, match="file_no must be unique"):
        DoctorCaseSnapshot(rounds=[_round(1, 10, [4, 4])])


def test_case_round_carries_an_optional_dispatch_date() -> None:
    rnd = CaseRound(
        no=1, kind=RoundKind.PRIMARY, send_id=5, dispatch_date=date(2026, 7, 10)
    )
    assert rnd.dispatch_date == date(2026, 7, 10)


def test_case_round_dispatch_date_defaults_to_none() -> None:
    assert CaseRound(no=1, kind=RoundKind.PRIMARY, send_id=5).dispatch_date is None


def test_question_ask_date_survives_the_json_round_trip() -> None:
    snap = DoctorCaseSnapshot(question_ask_date=date(2026, 7, 9))
    dumped = snap.model_dump(mode="json")
    assert DoctorCaseSnapshot.model_validate(dumped).question_ask_date == date(
        2026, 7, 9
    )


def test_a_stored_snapshot_with_unique_ordinals_still_parses() -> None:
    snap = DoctorCaseSnapshot.model_validate(
        {
            "rounds": [
                _round(1, 10, [1, 2]).model_dump(),
                _round(2, 11, [3]).model_dump(),
            ]
        }
    )
    assert next_file_no(snap) == 4
