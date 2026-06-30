"""Drift-lock: ad_telegram never imports another feature project.

The forbidden set is derived live from `apps/` (every project except
ad_telegram itself) — see `tests/boundary_helpers`. It cannot silently narrow.
"""

from __future__ import annotations

from pathlib import Path

from apps import ad_telegram
from tests.boundary_helpers import forbidden_import_regex

_FORBIDDEN = forbidden_import_regex(exclude="ad_telegram")


def test_ad_telegram_has_no_cross_project_imports() -> None:
    assert ad_telegram.__file__ is not None
    root = Path(ad_telegram.__file__).parent
    offenders: list[str] = []
    for path in root.rglob("*.py"):
        for lineno, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            if _FORBIDDEN.match(line):
                offenders.append(f"{path.relative_to(root)}:{lineno}: {line.strip()}")
    assert offenders == [], (
        f"ad_telegram must import only libs/ — cross-project imports in: {offenders}"
    )
