"""The boot snapshot of the doctor registry (ф4 §4.10).

`DoctorRegistry` is loaded once at startup from the `doctor_groups` /
`doctor_partners` / `doctor_duties` tables (seed-then-restart). The dispatch
trigger and the group guard read it in memory — no per-message registry query.
"""

from __future__ import annotations

from dataclasses import dataclass

from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel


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
