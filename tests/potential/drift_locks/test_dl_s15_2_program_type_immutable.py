"""DL-S15-2: program_type is set ONCE — never updated.

Structural contract: the DB CHECK constraint enforces valid values. This test
verifies the contract at the code level:
1. Migration has a CHECK constraint on program_type.
2. No UPDATE … SET program_type appears in production code (outside tests).
"""

from __future__ import annotations

import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def test_migration_has_check_constraint() -> None:
    migration = PROJECT_ROOT / "db" / "migrations" / "potential" / "004_program_type.sql"
    assert migration.exists(), "Migration file missing"
    content = migration.read_text()
    assert "CHECK" in content.upper()
    assert "surrogate" in content
    assert "surrogate_donor" in content


def test_no_update_program_type_in_production_code() -> None:
    """No production Python file updates program_type via UPDATE SQL.
    The column is set-once (INSERT or one-time UPDATE from NULL to value).
    Any UPDATE SET program_type in production code breaks the immutability
    contract — S15b will add a set_program_type service that enforces
    NULL→value-only. This test watches for rogue UPDATEs."""
    pattern = re.compile(
        r"""(?:UPDATE|SET)\s+.*program_type""",
        re.IGNORECASE,
    )
    violations: list[str] = []
    for py_file in PROJECT_ROOT.rglob("*.py"):
        rel = py_file.relative_to(PROJECT_ROOT)
        if "test" in str(rel) or "__pycache__" in str(rel):
            continue
        content = py_file.read_text(errors="replace")
        for i, line in enumerate(content.splitlines(), 1):
            if pattern.search(line) and "migration" not in str(rel):
                violations.append(f"{rel}:{i}: {line.strip()}")
    assert not violations, (
        "Found UPDATE program_type in production code "
        f"(violates DL-S15-2 immutability):\n" + "\n".join(violations)
    )


def test_migration_005_creates_set_program_type_function() -> None:
    migration = (
        PROJECT_ROOT
        / "db" / "migrations" / "potential" / "005_set_program_type_function.sql"
    )
    assert migration.exists(), "Migration 005 missing"
    content = migration.read_text()
    upper = content.upper()
    assert "CREATE OR REPLACE FUNCTION" in upper
    assert "CALL_BOT.SET_PROGRAM_TYPE" in upper
    assert "RETURNS BOOLEAN" in upper
    assert "WHERE PROGRAM_TYPE IS NULL" in upper
    assert "RETURN FOUND" in upper
