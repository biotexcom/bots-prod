"""G5 drift-lock (f7 Task 2, re-pinned f8b T2): the observer seam must NEVER
leak to a DM surface — `BrainTurnDeps.observer_seam` defaults None, and only
the two GROUP runners (doctor + lab dialog) may construct an `ObserverSeam`."""

from __future__ import annotations

import re
from dataclasses import fields
from pathlib import Path

from libs.flows.brain_dialog import BrainTurnDeps

_ROOT = Path(__file__).resolve().parents[3]

# The ONLY files allowed to wire an ObserverSeam (the two group batch runners).
_GROUP_RUNNERS = (
    _ROOT / "apps/doctor/features/dialog/runner.py",
    _ROOT / "apps/lab/features/dialog/runner.py",
)
# DM adapters that construct BrainTurnDeps and must stay observer-free.
_DM_ADAPTERS = (
    _ROOT
    / "apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py",
)

_OBSERVER_SEAM = re.compile(r"observer_seam\s*=\s*ObserverSeam")


def test_observer_seam_field_defaults_none() -> None:
    field = {f.name: f for f in fields(BrainTurnDeps)}["observer_seam"]
    assert field.default is None


def test_legacy_observer_fields_are_gone() -> None:
    # f8b T2: `observer: bool` + `on_reply_posted` collapsed into ONE seam.
    names = {f.name for f in fields(BrainTurnDeps)}
    assert "observer" not in names and "on_reply_posted" not in names


def test_dm_adapters_never_wire_an_observer_seam() -> None:
    for path in _DM_ADAPTERS:
        assert not _OBSERVER_SEAM.search(path.read_text(encoding="utf-8")), (
            f"DM adapter wires an ObserverSeam: {path}"
        )


def test_observer_seam_appears_only_in_group_runners() -> None:
    allowed = set(_GROUP_RUNNERS)
    offenders: list[Path] = []
    for path in (_ROOT / "apps").rglob("*.py"):
        if path in allowed or "test" in path.parts:
            continue
        if _OBSERVER_SEAM.search(path.read_text(encoding="utf-8")):
            offenders.append(path)
    assert not offenders, f"ObserverSeam wired outside the group runners: {offenders}"
