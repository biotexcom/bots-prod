"""DoctorCaseSnapshot helpers — append-only file ordinals + tolerant parse."""

from __future__ import annotations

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
