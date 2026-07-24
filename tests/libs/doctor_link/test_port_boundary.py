"""Drift-lock for the potential→doctor seam (ф4 design D3/§4.4):
`libs/doctor_link` imports stdlib (enum/dataclasses/typing) + `libs.lab_link` +
`libs.models.enums` ONLY — it is the ONLY crossing between `apps/potential` and
the doctor conduit (ф5 added the reverse verdict port on the same module)."""

from __future__ import annotations

import ast
from pathlib import Path

_ALLOWED_ROOTS = {"typing", "dataclasses", "enum", "collections", "__future__"}
# fix-2 F2-45: the port names the shared speaker vocabulary, so it may import the
# leaf enum module — `libs/models/enums.py` itself imports only enum + typing, so
# it drags neither aiogram/dishka nor `apps.*` into the seam, and both sides
# already depend on it. Nothing WIDER than these two libs modules may join.
_ALLOWED_LIBS_MODULES = {"libs.lab_link", "libs.models.enums"}


def test_doctor_link_imports_stay_narrow() -> None:
    src = Path("libs/doctor_link/__init__.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            root = module.split(".")[0]
            assert root in _ALLOWED_ROOTS or module in _ALLOWED_LIBS_MODULES, module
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
