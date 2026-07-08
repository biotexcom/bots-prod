"""compute_program_age_block — the ONE age/program rule (fix-3 §4.5A)."""

from __future__ import annotations

from datetime import date

import pytest

from apps.potential.services.program_age_block import (
    AgeSource,
    ProgramAgeBlock,
    compute_program_age_block,
)

TODAY = date(2026, 7, 8)


def _block(
    *,
    dob: date | None = None,
    anketa_age: int | None = None,
    effective_program: str | None = None,
    donor_rejected: bool = False,
    today: date | None = None,
) -> ProgramAgeBlock:
    # Explicit today= freeze (testing.md #16): the age math must never read the
    # real clock, else the boundary tests silently rot as fixture DOBs age.
    return compute_program_age_block(
        dob=dob,
        anketa_age=anketa_age,
        effective_program=effective_program,
        donor_rejected=donor_rejected,
        today=today if today is not None else TODAY,
    )


@pytest.mark.parametrize(
    ("dob", "full_stop"),
    [
        (date(1986, 7, 8), False),  # exactly 40 — allowed (inclusive max)
        (date(1985, 7, 8), True),  # 41
    ],
)
def test_passport_40_41_boundary(dob: date, full_stop: bool) -> None:
    b = _block(dob=dob)
    assert b.full_stop is full_stop
    assert b.soft_age_warning is False
    assert b.source is AgeSource.PASSPORT


@pytest.mark.parametrize(("age", "soft"), [(40, False), (41, True)])
def test_anketa_only_is_soft(age: int, soft: bool) -> None:
    b = _block(anketa_age=age)
    assert b.full_stop is False
    assert b.soft_age_warning is soft
    assert b.source is AgeSource.ANKETA


def test_passport_wins_over_anketa() -> None:
    b = _block(dob=date(1990, 1, 1), anketa_age=46)
    assert b.source is AgeSource.PASSPORT
    assert b.full_stop is False and b.soft_age_warning is False


@pytest.mark.parametrize(("age", "blocked"), [(31, False), (32, True)])
def test_donor_31_32_boundary(age: int, blocked: bool) -> None:
    b = _block(anketa_age=age)
    assert b.donor_blocked is blocked
    assert b.donor_blocked_by == ("age" if blocked else None)


def test_doctor_rejection_blocks_donor_at_any_age() -> None:
    b = _block(anketa_age=25, donor_rejected=True)
    assert b.donor_blocked is True and b.donor_blocked_by == "doctor"


def test_doctor_beats_age_as_the_cause() -> None:
    assert _block(anketa_age=34, donor_rejected=True).donor_blocked_by == "doctor"


def test_unknown_age_does_not_block_donor() -> None:
    b = _block()
    assert b.age is None and b.donor_blocked is False


@pytest.mark.parametrize(
    ("program", "blocked"),
    [("donor", True), ("surrogate_donor", True), ("surrogate", False), (None, False)],
)
def test_dif_blocked_by_program(program: str | None, blocked: bool) -> None:
    assert _block(effective_program=program).dif_blocked_by_program is blocked
