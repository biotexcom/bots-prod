"""ф5: the registry answers the two verdict questions — which duty routes a
case (the fold discriminator) and which doctors serve a group (case lookup scope,
Clarify 10: thread ids are unique per GROUP only)."""

from __future__ import annotations

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel


def _duty(
    duty_id: int,
    doctor_id: int,
    duty: DoctorDutyKind,
    *,
    tg_group_id: int = -100_1,
    group_db_id: int = 1,
    telegram_id: int = 500,
) -> DutyRow:
    return DutyRow(
        duty_id=duty_id,
        doctor_id=doctor_id,
        doctor_telegram_id=telegram_id,
        doctor_full_name=f"Доктор {doctor_id}",
        duty=duty,
        group_db_id=group_db_id,
        tg_group_id=tg_group_id,
        is_primary=True,
    )


def _registry() -> DoctorRegistry:
    return DoctorRegistry(
        groups=(
            DoctorGroupConfig(
                group_db_id=1, tg_group_id=-100_1, label=DoctorGroupLabel.DOCTOR_1
            ),
            DoctorGroupConfig(
                group_db_id=2, tg_group_id=-100_2, label=DoctorGroupLabel.DOCTOR_2
            ),
        ),
        duties=(
            _duty(1, 10, DoctorDutyKind.SURROGATE_VERDICT, telegram_id=500),
            _duty(
                2,
                20,
                DoctorDutyKind.DONOR_VERDICT,
                tg_group_id=-100_2,
                group_db_id=2,
                telegram_id=600,
            ),
            _duty(3, 30, DoctorDutyKind.VERDICT_OVERRIDE, telegram_id=700),
        ),
    )


def test_routing_duty_names_the_doctors_verdict_duty() -> None:
    reg = _registry()
    assert reg.routing_duty_for_doctor(10) is DoctorDutyKind.SURROGATE_VERDICT
    assert reg.routing_duty_for_doctor(20) is DoctorDutyKind.DONOR_VERDICT


def test_routing_duty_excludes_the_chief_doctors_override() -> None:
    # The главврач holds an OVERRIDE duty — it never routes a case (he has no
    # cases of his own); a case whose doctor holds only it is a registry mis-seed.
    assert _registry().routing_duty_for_doctor(30) is None
    assert _registry().routing_duty_for_doctor(999) is None


def test_doctor_ids_are_scoped_to_the_group() -> None:
    reg = _registry()
    assert reg.doctor_ids(-100_1) == frozenset({10, 30})
    assert reg.doctor_ids(-100_2) == frozenset({20})
    assert reg.doctor_ids(-999) == frozenset()


def test_duty_row_for_doctor_carries_the_group_ids() -> None:
    row = _registry().duty_row_for_doctor(10)
    assert row is not None
    assert (row.tg_group_id, row.group_db_id) == (-100_1, 1)
    assert _registry().duty_row_for_doctor(999) is None


def test_config_for_db_id_returns_the_group_by_its_db_id() -> None:
    reg = _registry()
    cfg1, cfg2 = reg.config_for_db_id(1), reg.config_for_db_id(2)
    assert cfg1 is not None and cfg2 is not None
    assert cfg1.tg_group_id == -100_1
    assert cfg2.tg_group_id == -100_2
    assert reg.config_for_db_id(99) is None  # unknown group


def test_duty_for_is_scoped_to_one_group() -> None:
    reg = _registry()
    # doctor 10 serves group 1; doctor 20 serves group 2.
    duty_10_1, duty_20_2 = reg.duty_for(10, 1), reg.duty_for(20, 2)
    assert duty_10_1 is not None and duty_20_2 is not None
    assert duty_10_1.duty is DoctorDutyKind.SURROGATE_VERDICT
    assert duty_20_2.duty is DoctorDutyKind.DONOR_VERDICT
    # doctor 10 holds NO duty in group 2 — the two-group landmine.
    assert reg.duty_for(10, 2) is None
