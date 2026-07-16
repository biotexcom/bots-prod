"""G5 drift-lock (f7 Task 2): the observer keyboard variant must NEVER leak to
a DM surface — `BrainTurnDeps.observer` defaults False, and only the two GROUP
runners (doctor + lab dialog) may construct deps with `observer=True`."""

from __future__ import annotations

import re
from dataclasses import MISSING, fields
from pathlib import Path

from libs.flows.brain_dialog import BrainTurnDeps

_ROOT = Path(__file__).resolve().parents[3]

# The ONLY files allowed to pass observer=True (the two group batch runners).
_GROUP_RUNNERS = (
    _ROOT / "apps/doctor/features/dialog/runner.py",
    _ROOT / "apps/lab/features/dialog/runner.py",
)
# DM adapters that construct BrainTurnDeps and must stay observer-free.
_DM_ADAPTERS = (
    _ROOT
    / "apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py",
)

_OBSERVER_TRUE = re.compile(r"observer\s*=\s*True")


def test_observer_field_defaults_false() -> None:
    field = {f.name: f for f in fields(BrainTurnDeps)}["observer"]
    assert field.default is False


def test_on_reply_posted_defaults_none() -> None:
    field = {f.name: f for f in fields(BrainTurnDeps)}["on_reply_posted"]
    assert field.default is None or field.default is MISSING


def test_dm_adapters_never_pass_observer_true() -> None:
    for path in _DM_ADAPTERS:
        assert not _OBSERVER_TRUE.search(path.read_text(encoding="utf-8")), (
            f"DM adapter passes observer=True: {path}"
        )


def test_observer_true_appears_only_in_group_runners() -> None:
    allowed = set(_GROUP_RUNNERS)
    offenders: list[Path] = []
    for path in (_ROOT / "apps").rglob("*.py"):
        if path in allowed or "test" in path.parts:
            continue
        if _OBSERVER_TRUE.search(path.read_text(encoding="utf-8")):
            offenders.append(path)
    assert not offenders, f"observer=True outside the group runners: {offenders}"
