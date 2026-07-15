"""The boot snapshot of the doctor registry (ф4 §4.10).

`DoctorRegistry` is loaded once at startup from the `doctor_groups` /
`doctor_partners` / `doctor_duties` tables (seed-then-restart). The dispatch
trigger and the group guard read it in memory — no per-message registry query.
"""

from __future__ import annotations

from dataclasses import dataclass

from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel

# The duties that ROUTE a girl to a doctor (a chief's override is not one).
_VERDICT_DUTIES = frozenset(
    {DoctorDutyKind.SURROGATE_VERDICT, DoctorDutyKind.DONOR_VERDICT}
)


@dataclass(frozen=True, slots=True)
class DoctorGroupConfig:
    """One doctor Telegram group as the registry sees it."""

    group_db_id: int
    tg_group_id: int
    label: DoctorGroupLabel


@dataclass(frozen=True, slots=True)
class DutyRow:
    """A doctor's verdict duty plus the group it is served in."""

    duty_id: int
    doctor_id: int
    doctor_telegram_id: int
    doctor_full_name: str
    duty: DoctorDutyKind
    group_db_id: int
    tg_group_id: int
    is_primary: bool


@dataclass(frozen=True, slots=True)
class DoctorRegistry:
    """The boot snapshot of who receives which duty in which group."""

    groups: tuple[DoctorGroupConfig, ...]
    duties: tuple[DutyRow, ...]

    def primary_for(self, duty: DoctorDutyKind) -> DutyRow | None:
        """The single active primary duty holder, or None (registry mis-seed)."""
        for row in self.duties:
            if row.duty == duty and row.is_primary:
                return row
        return None

    def group_ids(self) -> frozenset[int]:
        """Every configured doctor Telegram group id."""
        return frozenset(g.tg_group_id for g in self.groups)

    def config_for(self, tg_group_id: int) -> DoctorGroupConfig | None:
        """The group config for a Telegram group id, or None if unknown."""
        for group in self.groups:
            if group.tg_group_id == tg_group_id:
                return group
        return None

    def duty_holder_ids(self, tg_group_id: int) -> frozenset[int]:
        """Telegram ids of every duty holder posting into this group."""
        return frozenset(
            row.doctor_telegram_id
            for row in self.duties
            if row.tg_group_id == tg_group_id
        )

    def doctor_ids(self, tg_group_id: int) -> frozenset[int]:
        """DB doctor ids serving this group — the case-lookup scope (ф5): a
        topic thread id is unique per GROUP only, and there are two groups."""
        return frozenset(
            row.doctor_id for row in self.duties if row.tg_group_id == tg_group_id
        )

    def duty_row_for_doctor(self, doctor_id: int) -> DutyRow | None:
        """The doctor's first duty row — carries his group ids (ф5 rights)."""
        for row in self.duties:
            if row.doctor_id == doctor_id:
                return row
        return None

    def duty_row_for(self, *, tg_group_id: int, telegram_id: int) -> DutyRow | None:
        """The duty row for this exact (group, person) pair — the ONE home the
        speaker attribution and the verdict rights both read from (each used to
        loop `duties` itself, which is registry knowledge leaking into services)."""
        for row in self.duties:
            if row.tg_group_id == tg_group_id and row.doctor_telegram_id == telegram_id:
                return row
        return None

    def config_for_db_id(self, group_db_id: int) -> DoctorGroupConfig | None:
        """The group config by its DB id — the case-scoped routing read (ф5а)."""
        for group in self.groups:
            if group.group_db_id == group_db_id:
                return group
        return None

    def duty_for(self, doctor_id: int, group_db_id: int) -> DutyRow | None:
        """The doctor's duty row IN one group — prefer this over
        duty_row_for_doctor whenever the case knows its own group (ф5а §4.9)."""
        for row in self.duties:
            if row.doctor_id == doctor_id and row.group_db_id == group_db_id:
                return row
        return None

    def config_for_doctor(self, doctor_id: int) -> DoctorGroupConfig | None:
        """The doctor's group config — his first duty row whose group is known.
        The ONE home for «which group does this doctor work in» (a caller that
        loops `duties` itself is duplicating registry knowledge)."""
        for row in self.duties:
            if row.doctor_id == doctor_id:
                cfg = self.config_for(row.tg_group_id)
                if cfg is not None:
                    return cfg
        return None

    def routing_duty_for_doctor(self, doctor_id: int) -> DoctorDutyKind | None:
        """The case's routing duty = the doctor's VERDICT duty (ф5 fold
        discriminator). `verdict_override` (главврач) is excluded: he holds no
        cases of his own, so it can never route one."""
        for row in self.duties:
            if row.doctor_id == doctor_id and row.duty in _VERDICT_DUTIES:
                return row.duty
        return None
