"""Drift-lock for the potential→doctor seam (ф4 design D3/§4.4):
`libs/doctor_link` imports stdlib (enum/dataclasses/typing) + `libs.lab_link`
ONLY — it is the ONLY crossing between `apps/potential` and the doctor conduit
(ф5 added the reverse verdict port on the same module)."""

from __future__ import annotations

import ast
from pathlib import Path

_ALLOWED_ROOTS = {"typing", "dataclasses", "enum", "collections", "__future__"}


def test_doctor_link_imports_stay_narrow() -> None:
    src = Path("libs/doctor_link/__init__.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            root = module.split(".")[0]
            assert root in _ALLOWED_ROOTS or module == "libs.lab_link", module
        elif isinstance(node, ast.Import):
            for a in node.names:
                assert a.name.split(".")[0] in _ALLOWED_ROOTS, a.name


def test_potential_reaches_doctor_only_via_the_seam() -> None:
    # apps/potential must never import apps.doctor directly — the port is it.
    hits = [
        p
        for p in Path("apps/potential").rglob("*.py")
        if "apps.doctor" in p.read_text(encoding="utf-8")
    ]
    assert hits == []
