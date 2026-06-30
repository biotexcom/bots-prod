"""Drift-lock: ad_telegram never imports another feature project."""

from __future__ import annotations

import re
from pathlib import Path

from apps import ad_telegram

_FORBIDDEN = re.compile(
    r"^\s*(?:from|import)\s+apps\.(call_bot|potential|qa)\b", re.MULTILINE
)


def test_ad_telegram_has_no_cross_project_imports() -> None:
    assert ad_telegram.__file__ is not None
    root = Path(ad_telegram.__file__).parent
    offenders: list[str] = []
    for path in root.rglob("*.py"):
        if _FORBIDDEN.search(path.read_text(encoding="utf-8")):
            offenders.append(str(path.relative_to(root)))
    assert offenders == [], (
        f"ad_telegram must import only libs/ — cross-project imports in: {offenders}"
    )
