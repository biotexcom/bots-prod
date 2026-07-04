"""Drift-lock (1c §4.9): libs/core/lab_registry.py is DELETED and no code —
prod or test — mentions it (case-insensitive) outside this very file."""

from __future__ import annotations

from pathlib import Path


def test_lab_registry_extinct() -> None:
    assert not Path("libs/core/lab_registry.py").exists()
    hits = [
        p
        for p in Path(".").rglob("*.py")
        if "__pycache__" not in p.parts
        and ".venv" not in p.parts
        and "lab_registry" in p.read_text(encoding="utf-8", errors="ignore").lower()
        and p != Path("tests/apps/lab/test_lab_registry_extinct.py")
    ]
    assert hits == []
