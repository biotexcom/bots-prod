"""Drift-lock (monorepo boundary, CLAUDE.md): qa/ production code must not import
a sibling FEATURE project. Shared code lives in libs/ — the report surface injects
the libs `ReportFileBuilder` Protocol and catches `libs.core.errors.ReportBuildError`,
NOT `potential.*`.

The forbidden set (every project except qa) is derived live from `apps/` — see
`tests/boundary_helpers`. It cannot silently narrow.

ONE grandfathered exception: `apps.call_bot.services.protocols` (the `QATabHandler`
Protocol) predates this rule's enforcement for qa; it is an interface import, not
concrete code. New concrete sibling imports — including any `potential` import —
must FAIL this test.
"""

from __future__ import annotations

from pathlib import Path

from apps import qa
from tests.boundary_helpers import forbidden_import_regex

_IMPORT = forbidden_import_regex(exclude="qa")
_ALLOWED = frozenset({"apps.call_bot.services.protocols"})


def test_qa_source_has_no_feature_project_imports() -> None:
    assert qa.__file__ is not None
    root = Path(qa.__file__).parent
    offenders: list[str] = []
    for path in root.rglob("*.py"):
        for lineno, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            m = _IMPORT.match(line)
            if m and "apps." + m.group("mod") not in _ALLOWED:
                offenders.append(f"{path.relative_to(root)}:{lineno}: {line.strip()}")
    assert offenders == [], (
        "qa/ must import only libs/ + stdlib (shared code lives in libs/); "
        f"offenders: {offenders}"
    )
