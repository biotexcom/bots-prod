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


def test_relay_origin_round_trips_through_dump() -> None:
    # f8c R4: the origin rides the delivered manager_msg ref as a plain dict.
    from libs.lab_link import RelayOrigin

    origin = RelayOrigin(
        pid=7, contact_id=99, case_id=3, duty="donor_verdict", doctor_group_id=-555
    )
    assert origin.dump() == {
        "pid": 7,
        "contact_id": 99,
        "case_id": 3,
        "duty": "donor_verdict",
        "doctor_group_id": -555,
    }
    none_origin = RelayOrigin(
        pid=1, contact_id=None, case_id=None, duty=None, doctor_group_id=None
    )
    assert none_origin.dump()["duty"] is None


def test_relay_origin_parse_round_trip_and_malformed() -> None:
    # TD review #1: the two documented branches parse back; malformed/legacy
    # blobs (no pid, neither branch present, not a dict) refuse with None so
    # the press gate refuses instead of a mid-delivery KeyError.
    from libs.lab_link import RelayOrigin

    bound = RelayOrigin(
        pid=7, contact_id=99, case_id=3, duty="donor_verdict", doctor_group_id=None
    )
    assert RelayOrigin.parse(bound.dump()) == bound
    girl_less = RelayOrigin(
        pid=8, contact_id=None, case_id=None, duty=None, doctor_group_id=-555
    )
    assert RelayOrigin.parse(girl_less.dump()) == girl_less
    assert RelayOrigin.parse(None) is None
    assert RelayOrigin.parse({"pid": "7"}) is None  # pid not int
    assert RelayOrigin.parse({"pid": 7}) is None  # neither branch
    assert RelayOrigin.parse({"pid": 7, "contact_id": 99}) is None  # duty missing
