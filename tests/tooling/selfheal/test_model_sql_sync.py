"""Drift-lock: every model.py StrEnum mirrors its SQL CHECK list 1:1.

model.py's own contract says "a NEW member = enum member + a new migration
widening the CHECK" — a two-file edit that drifts silently without this pin.
"""

from __future__ import annotations

import re
from enum import StrEnum
from pathlib import Path

import pytest

from tooling.selfheal.model import (
    FoundBy,
    Importance,
    Kind,
    Provenance,
    RepairStatus,
    RotSpeed,
    World,
)

_SQL = (
    Path(__file__).parents[3] / "tooling/selfheal/db/migrations/001_init.sql"
).read_text(encoding="utf-8")


def _check_values(table: str, column: str) -> set[str]:
    """The quoted values of the column's CHECK list inside one CREATE TABLE."""
    block_match = re.search(
        rf"CREATE TABLE {table} \((.*?)\n\);", _SQL, flags=re.DOTALL
    )
    assert block_match is not None, f"no CREATE TABLE {table} block found"
    check_match = re.search(
        rf"{column}[^,]*?CHECK \({column} IN\s*\(([^)]*)\)",
        block_match.group(1),
        flags=re.DOTALL,
    )
    assert check_match is not None, f"no CHECK list for {table}.{column}"
    return set(re.findall(r"'([a-z_]+)'", check_match.group(1)))


@pytest.mark.parametrize(
    ("enum_type", "table", "column"),
    [
        (World, "artifacts", "world"),
        (Kind, "artifacts", "kind"),
        (RotSpeed, "artifacts", "rot_speed"),
        (Importance, "artifacts", "importance"),
        (FoundBy, "repairs", "found_by"),
        (Provenance, "repairs", "provenance"),
        (RepairStatus, "repairs", "status"),
    ],
)
def test_enum_matches_sql_check(
    enum_type: type[StrEnum], table: str, column: str
) -> None:
    assert {member.value for member in enum_type} == _check_values(table, column)
