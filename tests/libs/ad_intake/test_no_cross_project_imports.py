"""Drift-lock: the shared intake core imports no feature project."""

from __future__ import annotations

import re
from pathlib import Path

import libs.ad_intake as core

_FORBIDDEN = re.compile(
    r"^\s*(?:from|import)\s+apps\.(call_bot|potential|qa|ad_telegram|ad_whatsapp)\b",
    re.MULTILINE,
)


def test_ad_intake_core_has_no_cross_project_imports() -> None:
    assert core.__file__ is not None
    root = Path(core.__file__).parent
    offenders: list[str] = []
    for path in root.rglob("*.py"):
        if _FORBIDDEN.search(path.read_text(encoding="utf-8")):
            offenders.append(str(path.relative_to(root)))
    assert offenders == [], (
        f"libs/ad_intake must import only libs/ + stdlib — offenders: {offenders}"
    )
