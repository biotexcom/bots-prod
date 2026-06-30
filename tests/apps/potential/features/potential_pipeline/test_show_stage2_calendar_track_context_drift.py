"""Drift-lock: every show_stage2_calendar(...) call that passes full_ru_override=
must also pass track_context= — prevents a future flow from re-introducing the
bug #4 omission (text dropped above the calendar)."""

from __future__ import annotations

import re
from pathlib import Path

_HANDLERS = (
    Path(__file__).resolve().parents[5]
    / "potential"
    / "features"
    / "potential_pipeline"
    / "handlers"
)
_CALL_RE = re.compile(r"show_stage2_calendar\((.*?)\n\s*\)", re.DOTALL)


def test_every_override_call_passes_track_context() -> None:
    offenders: list[str] = []
    for path in _HANDLERS.rglob("*.py"):
        src = path.read_text(encoding="utf-8")
        for match in _CALL_RE.finditer(src):
            block = match.group(1)
            if "full_ru_override=" in block and "track_context=" not in block:
                offenders.append(str(path.relative_to(_HANDLERS.parent)))
    assert not offenders, (
        f"show_stage2_calendar calls missing track_context: {offenders}"
    )
