"""Drift-locks for the potential→lab seam (foundation §17, 1c §4.10):
`libs/lab_link` imports stdlib/typing ONLY, and `apps/potential` never
imports `apps.lab` — the port is the ONLY crossing."""

from __future__ import annotations

import ast
from pathlib import Path

_ALLOWED_ROOTS = {"datetime", "typing", "collections", "dataclasses", "__future__"}


def test_lab_link_imports_stdlib_only() -> None:
    src = Path("libs/lab_link/__init__.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert (node.module or "").split(".")[0] in _ALLOWED_ROOTS, node.module
        elif isinstance(node, ast.Import):
            for a in node.names:
                assert a.name.split(".")[0] in _ALLOWED_ROOTS, a.name


def test_potential_never_imports_apps_lab() -> None:
    hits = [
        p
        for p in Path("apps/potential").rglob("*.py")
        if "apps.lab" in p.read_text(encoding="utf-8")
    ]
    assert hits == []


def test_lab_never_imports_apps_potential() -> None:
    # 1d Task 6: the lab consumes ONLY the libs.lab_link names — the reverse
    # sink port must not tempt a direct apps.potential import.
    hits = [
        p
        for p in Path("apps/lab").rglob("*.py")
        if "apps.potential" in p.read_text(encoding="utf-8")
    ]
    assert hits == []
