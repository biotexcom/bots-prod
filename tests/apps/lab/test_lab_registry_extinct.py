"""Drift-lock (1c §4.9): libs/core/lab_registry.py is DELETED and no code —
prod or test — mentions it (case-insensitive) outside this very file."""

from __future__ import annotations

from pathlib import Path

from tests.boundary_helpers import iter_repo_files


def test_lab_registry_extinct() -> None:
    assert not Path("libs/core/lab_registry.py").exists()
    self_path = Path(__file__).resolve()
    hits = [
        p
        for p in iter_repo_files(suffix=".py")
        if p.resolve() != self_path
        and "lab_registry" in p.read_text(encoding="utf-8", errors="ignore").lower()
    ]
    assert hits == []
