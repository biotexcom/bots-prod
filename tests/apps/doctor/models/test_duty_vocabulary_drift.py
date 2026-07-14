"""Drift-lock: the duty vocabulary lives in THREE homes and they must agree.

1. `DoctorDutyKind` (apps/doctor) — what the registry reads out of the DB.
2. `DoctorLinkDuty` (libs/doctor_link) — the Literal that crosses the potential↔doctor
   seam and becomes the fold's 1st/2nd discriminator.
3. `doctor_duties.duty` (a plain `text` column — no CHECK constraint).

(2) deliberately OMITS `verdict_override`: the chief holds no cases of his own, so
his duty can never route a girl. That omission is a decision, not an oversight — and
without this lock, adding a fourth duty (or letting the chief route) would diverge
silently: the enum would grow, the Literal would not, and a girl would be dispatched
under a duty the fold cannot read.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import get_args

from apps.doctor.config import _VERDICT_DUTIES
from apps.doctor.models.enums import DoctorDutyKind
from libs.doctor_link import DoctorLinkDuty

_MIGRATION = (
    Path(__file__).resolve().parents[4]
    / "db"
    / "migrations"
    / "call_bot"
    / "023_doctor_registry.sql"
)


def test_link_duties_are_the_routing_subset_of_the_enum() -> None:
    link = set(get_args(DoctorLinkDuty.__value__))
    everything = {d.value for d in DoctorDutyKind}

    assert link <= everything, "libs knows a duty the doctor app does not"
    # the chief's override routes nothing — it must NOT cross the seam
    assert DoctorDutyKind.VERDICT_OVERRIDE.value not in link
    # and the routing set the registry filters by IS exactly the seam's vocabulary
    assert {d.value for d in _VERDICT_DUTIES} == link


def test_every_duty_the_enum_knows_is_documented_in_the_migration() -> None:
    """The column is bare `text`; the allowed values live only in its comment, so
    the comment IS the contract a hand-seeded row is checked against."""
    sql = _MIGRATION.read_text(encoding="utf-8")
    comment = re.search(r"duty\s+text NOT NULL,\s*--(?P<vals>.+)", sql)
    assert comment is not None, "the duty column's value comment is gone"
    documented = set(re.findall(r"'([a-z_]+)'", comment.group("vals")))

    assert documented == {d.value for d in DoctorDutyKind}
