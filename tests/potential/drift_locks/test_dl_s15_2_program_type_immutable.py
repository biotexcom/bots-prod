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
    """No production Python file performs a SQL UPDATE on program_type.
    The column is set-once. S15b ships the set_program_type RPC which is the
    single allowed write site (NULL→value only). This test forbids the SQL
    assignment pattern `SET program_type = ...` in any production Python
    file — that's the only way an UPDATE could touch the column outside the
    RPC. The check is column-assignment-specific to avoid false positives on
    docstrings that include the words "set" and "program_type"."""
    pattern = re.compile(r"""SET\s+program_type\s*=""", re.IGNORECASE)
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
        "Found SET program_type = ... in production code "
        "(violates DL-S15-2 set-once contract):\n" + "\n".join(violations)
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
