"""Drift-lock: production Python never writes contact_phones directly.

Every phone write MUST funnel through the RPC call_bot.replace_contact_phones,
which de-dups by digits. A direct `INSERT INTO call_bot.contact_phones` in
non-test Python would bypass that guarantee (and the UNIQUE index would then
turn a duplicate array into a hard card-save failure). This test fails if such
a write appears outside tests.
"""

from __future__ import annotations

import re
from pathlib import Path

# live table only — *_trash inserts (move_to_trash) are a separate, allowed path
_INSERT = re.compile(r"INSERT\s+INTO\s+call_bot\.contact_phones\b(?!_trash)")
_ROOTS = ("apps/call_bot", "apps/potential", "libs")


def _python_sources() -> list[Path]:
    repo = Path(__file__).resolve().parents[4]
    files: list[Path] = []
    for root in _ROOTS:
        files.extend((repo / root).rglob("*.py"))
    return files


def test_sweep_actually_covers_the_app_roots() -> None:
    swept = {str(p) for p in _python_sources()}
    for marker in (
        "apps/call_bot/repositories/contact_phone_repo.py",
        "apps/potential/services/archive_service.py",
        "libs/ad_intake/repo.py",
    ):
        assert any(s.endswith(marker) for s in swept), (
            f"drift-lock sweeps nothing under {marker} — _ROOTS is stale"
        )


def test_no_direct_insert_into_contact_phones() -> None:
    offenders = [
        str(path)
        for path in _python_sources()
        if _INSERT.search(path.read_text(encoding="utf-8"))
    ]
    assert offenders == [], (
        "Direct INSERT INTO call_bot.contact_phones found — all phone writes "
        "must go through replace_contact_phones (digit de-dup): " + ", ".join(offenders)
    )
