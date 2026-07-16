"""ф5 §4.16-B3: WHO may pronounce a verdict — resolved from the registry, in
code, on every tap AND inside the tool (the UI is never trusted)."""

from __future__ import annotations

from unittest.mock import AsyncMock

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel
from apps.doctor.services.verdict_rights import VerdictActor, resolve_verdict_actor

_TG_GROUP = -100_1
_GROUP_DB = 1

_DOCTOR_TG = 500
_CHIEF_TG = 700
_NURSE_TG = 800
_STRANGER_TG = 900


def _registry() -> DoctorRegistry:
    def _row(duty_id: int, doctor_id: int, duty: DoctorDutyKind, tg: int) -> DutyRow:
        return DutyRow(
            duty_id=duty_id,
            doctor_id=doctor_id,
            doctor_telegram_id=tg,
            doctor_full_name="Иванова Наталья",
            duty=duty,
            group_db_id=_GROUP_DB,
            tg_group_id=_TG_GROUP,
            is_primary=True,
        )

    return DoctorRegistry(
        groups=(
            DoctorGroupConfig(
                group_db_id=_GROUP_DB,
                tg_group_id=_TG_GROUP,
                label=DoctorGroupLabel.DOCTOR_1,
            ),
        ),
        duties=(
            _row(1, 10, DoctorDutyKind.SURROGATE_VERDICT, _DOCTOR_TG),
            _row(2, 30, DoctorDutyKind.VERDICT_OVERRIDE, _CHIEF_TG),
        ),
    )


def _repo(*, nurse_id: int | None = None) -> AsyncMock:
    repo = AsyncMock()
    repo.nurse_id_of_group.return_value = nurse_id
    return repo


async def _resolve(
    telegram_id: int, *, nurse_id: int | None = None
) -> VerdictActor | None:
    return await resolve_verdict_actor(
        _registry(),
        _repo(nurse_id=nurse_id),
        duty="surrogate_verdict",
        tg_group_id=_TG_GROUP,
        group_db_id=_GROUP_DB,
        telegram_id=telegram_id,
    )


async def test_duty_doctor_may_pronounce() -> None:
    actor = await _resolve(_DOCTOR_TG)
    assert actor is not None
    assert actor.clinician_kind == "doctor"
    assert actor.clinician_id == 10  # doctor_partners.id, not the telegram id


async def test_chief_doctor_may_pronounce() -> None:
    actor = await _resolve(_CHIEF_TG)
    assert actor is not None
    assert actor.clinician_kind == "chief_doctor"
    assert actor.clinician_id == 30


async def test_nurse_is_refused_for_a_verdict() -> None:
    # f7 matrix: the nurse's right is repeat_entry ONLY — never the verdict
    # slice (her repeat right lives in resolve_decision_actor).
    assert await _resolve(_NURSE_TG, nurse_id=42) is None


async def test_stranger_and_manager_are_refused() -> None:
    assert await _resolve(_STRANGER_TG) is None
    assert await _resolve(_STRANGER_TG, nurse_id=None) is None


async def test_a_duty_in_the_OTHER_group_grants_no_rights_here() -> None:
    """The registry is group-scoped: a person may hold duty rows in BOTH doctor
    groups (a главврач is seeded per group). Matching on telegram_id alone would
    let a duty from group B authorize — and mis-attribute — a verdict typed in
    group A's topic. Every test until now used a one-group registry, so dropping
    the `tg_group_id` half of the filter kept the whole suite green.
    """
    other_tg_group = -100_999
    other_group_db = 99
    registry = DoctorRegistry(
        groups=(
            DoctorGroupConfig(
                group_db_id=_GROUP_DB,
                tg_group_id=_TG_GROUP,
                label=DoctorGroupLabel.DOCTOR_1,
            ),
            DoctorGroupConfig(
                group_db_id=other_group_db,
                tg_group_id=other_tg_group,
                label=DoctorGroupLabel.DOCTOR_2,
            ),
        ),
        duties=(
            DutyRow(
                duty_id=7,
                doctor_id=70,
                doctor_telegram_id=_DOCTOR_TG,
                doctor_full_name="Иванова Наталья",
                duty=DoctorDutyKind.SURROGATE_VERDICT,
                group_db_id=other_group_db,  # ← her duty lives in the OTHER group
                tg_group_id=other_tg_group,
                is_primary=True,
            ),
        ),
    )

    actor = await resolve_verdict_actor(
        registry,
        _repo(),
        duty="surrogate_verdict",
        tg_group_id=_TG_GROUP,  # ← but the case is in THIS one
        group_db_id=_GROUP_DB,
        telegram_id=_DOCTOR_TG,
    )
    assert actor is None
