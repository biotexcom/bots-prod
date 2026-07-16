"""Grill-5 drift-lock: every doctor Telegram send goes through the ONE post seam.

`sender.send_*` / `.send_media_group` may appear ONLY in the board service and the
card_ops helper — nowhere else in apps/doctor. A source-grep (testing.md §27), not
aiogram introspection, so it survives refactors.
"""

from __future__ import annotations

import re
from pathlib import Path

_SEND_CALL = re.compile(r"\.send_(?:photo|document|video|message|media_group)\s*\(")
_ALLOWED = {
    "apps/doctor/services/board_service.py",
    "apps/doctor/features/board/card_ops.py",
    # the one-time board-header bootstrap posts to the General thread (thread 1),
    # NOT a personal topic — outside grill-5's per-case post choke point.
    "apps/doctor/features/board/__init__.py",
    # f7 §4.3: the relay-proposal raise is its own deliberate post site — the
    # tool previews the outgoing text + files in the case topic via GroupSender.
    "apps/doctor/mcp_tools_observer.py",
    # f7 §4.10: the relay executor's sends are manager DMs (plain bot.*) plus
    # the LabDispatcher seam — not doctor-group traffic.
    "apps/doctor/services/relay_executor.py",
    # f7 §4.11: deliver_manager_message posts the manager's named question into
    # the case topic through the GroupSender — a deliberate post seam.
    "apps/doctor/adapters/doctor_link.py",
}


def test_sends_only_through_the_post_seam() -> None:
    offenders: list[str] = []
    for path in Path("apps/doctor").rglob("*.py"):
        rel = path.as_posix()
        if rel in _ALLOWED:
            continue
        if _SEND_CALL.search(path.read_text(encoding="utf-8")):
            offenders.append(rel)
    assert offenders == [], f"raw sends outside the seam: {offenders}"
