"""Positive control for the cross-project boundary drift-lock machinery.

If `forbidden_import_regex` ever stops matching a known-bad import, every
boundary lock that uses it would pass vacuously (green for the wrong reason).
These tests fail the moment that happens — so the locks can't silently go blind.
"""

from __future__ import annotations

from tests.boundary_helpers import apps_projects, forbidden_import_regex


def test_apps_projects_discovers_the_real_tree() -> None:
    projects = apps_projects()
    # The five projects that exist today must all be discovered.
    assert {"call_bot", "potential", "qa", "lab", "ad_telegram"} <= projects
    # Private/dunder dirs are never projects.
    assert not any(name.startswith("_") for name in projects)


def test_regex_matches_every_sibling_import() -> None:
    pattern = forbidden_import_regex(exclude="ad_telegram")
    # Every project EXCEPT the excluded self must be caught — incl. `lab`,
    # which the old hardcoded lists were all missing.
    for proj in apps_projects() - {"ad_telegram"}:
        assert pattern.match(f"from apps.{proj}.x import y"), proj
        assert pattern.match(f"import apps.{proj}.x"), proj


def test_regex_excludes_self_and_libs() -> None:
    pattern = forbidden_import_regex(exclude="ad_telegram")
    assert pattern.match("from apps.ad_telegram.handlers import x") is None
    assert pattern.match("from libs.core.i18n import _t") is None
    assert pattern.match("import os") is None


def test_empty_exclude_forbids_all_projects() -> None:
    # libs/ code may import NO feature project — nothing is excluded.
    pattern = forbidden_import_regex()
    for proj in apps_projects():
        assert pattern.match(f"from apps.{proj}.x import y"), proj


def test_mod_group_captures_full_dotted_path() -> None:
    pattern = forbidden_import_regex(exclude="qa")
    m = pattern.match("from apps.call_bot.services.protocols import QATabHandler")
    assert m is not None
    assert m.group("mod") == "call_bot.services.protocols"
