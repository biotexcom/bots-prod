"""f7 decision-rights matrix (owner FINAL 2026-07-16, per person):
group 1 (duty=surrogate_verdict) — chief doctor Y/Y/Y · doctor Y/Y/Y ·
nurse N/Y/N (repeat-entry only); group 2 (duty=donor_verdict) — the duty
doctor ONLY, for all three kinds."""

from __future__ import annotations

from typing import Literal
from unittest.mock import AsyncMock

import pytest

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel
from apps.doctor.services.decision_rights import (
    DecisionKind,
    resolve_press_actor,
    resolve_voiced_actor,
)
from apps.doctor.services.verdict_rights import (
    ChiefDoctorActor,
    DoctorActor,
    NurseActor,
    VerdictActor,
)

_G1_TG, _G1_DB = -100_1, 1
_G2_TG, _G2_DB = -100_2, 2

_DOCTOR1_TG = 500  # group-1 duty doctor (doctor_partners.id 10)
_DOCTOR2_TG = 600  # group-2 duty doctor (doctor_partners.id 20)
_CHIEF_TG = 700  # verdict_override rows in BOTH groups (id 30)
_NURSE_TG = 800  # nurses.id 42 (group 1)
_STRANGER_TG = 900


def _row(
    duty_id: int, doctor_id: int, duty: DoctorDutyKind, tg: int, *, g: int
) -> DutyRow:
    return DutyRow(
        duty_id=duty_id,
        doctor_id=doctor_id,
        doctor_telegram_id=tg,
        doctor_full_name="Иванова Наталья",
        duty=duty,
        group_db_id=_G1_DB if g == 1 else _G2_DB,
        tg_group_id=_G1_TG if g == 1 else _G2_TG,
        is_primary=True,
    )


def _registry() -> DoctorRegistry:
    return DoctorRegistry(
        groups=(
            DoctorGroupConfig(
                group_db_id=_G1_DB, tg_group_id=_G1_TG, label=DoctorGroupLabel.DOCTOR_1
            ),
            DoctorGroupConfig(
                group_db_id=_G2_DB, tg_group_id=_G2_TG, label=DoctorGroupLabel.DOCTOR_2
            ),
        ),
        duties=(
            _row(1, 10, DoctorDutyKind.SURROGATE_VERDICT, _DOCTOR1_TG, g=1),
            _row(2, 30, DoctorDutyKind.VERDICT_OVERRIDE, _CHIEF_TG, g=1),
            _row(3, 20, DoctorDutyKind.DONOR_VERDICT, _DOCTOR2_TG, g=2),
            # The chief is seeded per group — his group-2 row grants NOTHING.
            _row(4, 30, DoctorDutyKind.VERDICT_OVERRIDE, _CHIEF_TG, g=2),
        ),
    )


def _repo(*, nurse_id: int | None = None) -> AsyncMock:
    repo = AsyncMock()
    repo.nurse_id_of_group.return_value = nurse_id
    return repo


async def _resolve(
    telegram_id: int,
    kind: DecisionKind,
    *,
    g: int = 1,
    nurse_id: int | None = None,
) -> VerdictActor | None:
    duty: Literal["surrogate_verdict", "donor_verdict"] = (
        "surrogate_verdict" if g == 1 else "donor_verdict"
    )
    return await resolve_voiced_actor(
        _registry(),
        _repo(nurse_id=nurse_id),
        kind=kind,
        duty=duty,
        tg_group_id=_G1_TG if g == 1 else _G2_TG,
        group_db_id=_G1_DB if g == 1 else _G2_DB,
        telegram_id=telegram_id,
    )


# -- press matrix (f8a §4.1): only the group's duty doctor may PRESS ----------


def _press(telegram_id: int, *, g: int = 1) -> DoctorActor | None:
    return resolve_press_actor(
        _registry(),
        tg_group_id=_G1_TG if g == 1 else _G2_TG,
        telegram_id=telegram_id,
    )


def test_press_duty_doctor_only_in_both_groups() -> None:
    d1 = _press(_DOCTOR1_TG, g=1)
    d2 = _press(_DOCTOR2_TG, g=2)
    assert isinstance(d1, DoctorActor) and d1.clinician_id == 10
    assert isinstance(d2, DoctorActor) and d2.clinician_id == 20


def test_press_chief_nurse_stranger_all_refused() -> None:
    for g in (1, 2):
        assert _press(_CHIEF_TG, g=g) is None
        assert _press(_NURSE_TG, g=g) is None
        assert _press(_STRANGER_TG, g=g) is None


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        (DecisionKind.VERDICT, None),
        (DecisionKind.REPEAT_ENTRY, NurseActor),
        (DecisionKind.PROGRAM_SWITCH, None),
    ],
)
async def test_group1_nurse_matrix(
    kind: DecisionKind, expected: type[NurseActor] | None
) -> None:
    actor = await _resolve(_NURSE_TG, kind, g=1, nurse_id=42)
    if expected is None:
        assert actor is None
    else:
        assert isinstance(actor, expected)
        assert actor.clinician_id == 42  # nurses.id


@pytest.mark.parametrize("kind", list(DecisionKind))
async def test_group1_chief_all_three(kind: DecisionKind) -> None:
    actor = await _resolve(_CHIEF_TG, kind, g=1)
    assert isinstance(actor, ChiefDoctorActor)
    assert actor.clinician_id == 30


@pytest.mark.parametrize("kind", list(DecisionKind))
async def test_group1_doctor_all_three(kind: DecisionKind) -> None:
    actor = await _resolve(_DOCTOR1_TG, kind, g=1)
    assert isinstance(actor, DoctorActor)
    assert actor.clinician_id == 10


@pytest.mark.parametrize("kind", list(DecisionKind))
async def test_group2_only_the_duty_doctor_decides(kind: DecisionKind) -> None:
    doctor = await _resolve(_DOCTOR2_TG, kind, g=2)
    assert isinstance(doctor, DoctorActor) and doctor.clinician_id == 20
    # The chief's group-2 override row grants nothing (owner matrix).
    assert await _resolve(_CHIEF_TG, kind, g=2) is None
    # The nurse's repeat right is a GROUP-1 right only.
    assert await _resolve(_NURSE_TG, kind, g=2, nurse_id=42) is None


async def test_stranger_is_none() -> None:
    for kind in DecisionKind:
        assert await _resolve(_STRANGER_TG, kind, g=1) is None
        assert await _resolve(_STRANGER_TG, kind, g=2) is None


def test_decision_kind_values_are_valid_observer_proposal_kinds() -> None:
    # Post-work drift-lock (type review #8): the brain writes DecisionKind
    # values into [[FACTS:]] and _classify_reply parses them as
    # ObserverProposalKind — two enums that libs/apps boundaries keep apart.
    # A renamed value on either side would silently fall to the VERDICT
    # fallback; this pin turns that drift into a red test.
    from libs.flows.observer_proposals import ObserverProposalKind

    assert {k.value for k in DecisionKind} <= {k.value for k in ObserverProposalKind}
