"""Drift-locks for the obzvon-gate flow: business-event logging + the gate
cross-project boundary (consumed by call_bot ONLY via the libs Protocol)."""

from __future__ import annotations

import re
from pathlib import Path

_GATE_SERVICE = Path("apps/potential/services/obzvon_gate_service.py")
_SWEEP = Path("apps/call_bot/services/lock_sweep.py")


def test_recompute_emits_business_events() -> None:
    src = _GATE_SERVICE.read_text(encoding="utf-8")
    assert "obzvon_lock_recomputed" in src
    assert "obzvon_lock_recompute_failed" in src


def test_sweep_flow_has_start_complete_and_failure() -> None:
    src = _SWEEP.read_text(encoding="utf-8")
    assert "obzvon_lock_sweep_started" in src
    assert "obzvon_lock_sweep_completed" in src
    assert "obzvon_lock_sweep_trainee_failed" in src


def test_call_bot_consumes_gate_only_via_libs_protocol() -> None:
    """call_bot must reach the gate ONLY through libs.ObzvonGateReader — never by
    importing the potential gate implementation (monorepo boundary)."""
    forbidden = re.compile(
        r"(obzvon_gate_service|ObzvonGateService|track_state\.gate_verdict"
        r"|redis_obzvon_lock|providers\.obzvon_gate)"
    )
    root = Path("call_bot")
    offenders = [
        str(p.relative_to(root))
        for p in root.rglob("*.py")
        if forbidden.search(p.read_text(encoding="utf-8"))
    ]
    assert offenders == [], (
        "call_bot must consume the gate via libs.ObzvonGateReader only — "
        f"offenders importing the potential gate impl: {offenders}"
    )
