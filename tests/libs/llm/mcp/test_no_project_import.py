"""Drift-lock: the shared MCP layer imports no feature project.

The forbidden set is every project under `apps/` — derived live from disk via
`tests/boundary_helpers`, so it cannot silently narrow.
"""

from __future__ import annotations

import pathlib

from tests.boundary_helpers import forbidden_import_regex

_FORBIDDEN = forbidden_import_regex()


def test_libs_mcp_has_no_feature_project_import() -> None:
    mcp_dir = pathlib.Path(__file__).resolve().parents[4] / "libs" / "llm" / "mcp"
    offenders: list[str] = []
    for path in mcp_dir.glob("*.py"):
        for lineno, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            if _FORBIDDEN.match(line):
                offenders.append(f"{path.name}:{lineno}: {line.strip()}")
    assert offenders == [], (
        f"libs/llm/mcp must not import feature projects: {offenders}"
    )
