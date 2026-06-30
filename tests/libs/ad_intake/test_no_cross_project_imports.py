"""Drift-lock: the shared intake core imports no feature project.

The forbidden set is every project under `apps/` (shared libs/ code may import
none) — derived live from disk via `tests/boundary_helpers`, so it cannot
silently narrow.
"""

from __future__ import annotations

from pathlib import Path

import libs.ad_intake as core
from tests.boundary_helpers import forbidden_import_regex

_FORBIDDEN = forbidden_import_regex()


def test_ad_intake_core_has_no_cross_project_imports() -> None:
    assert core.__file__ is not None
    root = Path(core.__file__).parent
    offenders: list[str] = []
    for path in root.rglob("*.py"):
        for lineno, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            if _FORBIDDEN.match(line):
                offenders.append(f"{path.relative_to(root)}:{lineno}: {line.strip()}")
    assert offenders == [], (
        f"libs/ad_intake must import only libs/ + stdlib — offenders: {offenders}"
    )
