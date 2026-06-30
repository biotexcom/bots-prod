"""Shared machinery for the monorepo cross-project boundary drift-locks.

The set of feature projects is **derived from the `apps/` directory**, never
hardcoded in each test. Two properties follow:

* A newly-added `apps/<proj>/` is auto-guarded — no test edit needed.
* The forbidden list **cannot silently narrow**. During the apps/ move a
  hand-edited regex group dropped `ad_whatsapp` and `visa` while every lock
  stayed green (the regex still matched *something*, so `offenders == []`
  held). With the list read live from disk, the only way to drop a project is
  to delete its directory — which is the correct behaviour.

`tests/test_boundary_helpers.py` is the positive control: it proves the derived
regex actually matches known-bad imports, excludes `self`, and ignores `libs.*`.
"""

from __future__ import annotations

import re
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent


def apps_projects() -> frozenset[str]:
    """Every feature-project package under `apps/` — the canonical project set.

    A child of `apps/` counts as a project iff it is a package (`__init__.py`)
    and not a dunder/private dir. Raises if none are found, so a broken helper
    or tree fails LOUDLY instead of making every boundary lock vacuous.
    """
    apps_dir = _REPO_ROOT / "apps"
    projects = frozenset(
        child.name
        for child in apps_dir.iterdir()
        if child.is_dir()
        and (child / "__init__.py").is_file()
        and not child.name.startswith("_")
    )
    if not projects:
        raise AssertionError(
            f"no feature projects discovered under {apps_dir} — the boundary "
            "drift-locks would be vacuous; helper or repo tree is broken"
        )
    return projects


def forbidden_import_regex(*, exclude: str = "") -> re.Pattern[str]:
    """Match `from|import apps.<proj>` for every project except `exclude`.

    `exclude` names the project under test (so an `apps/<proj>/` lock does not
    flag its own intra-project imports); pass `""` for shared `libs/` code,
    which may import no feature project at all. Group ``mod`` captures the
    dotted module after ``apps.`` so callers can apply a grandfather allow-list.
    Use ``.match(line)`` per source line for stable line numbers.
    """
    projects = apps_projects() - {exclude} if exclude else apps_projects()
    alternation = "|".join(sorted(re.escape(name) for name in projects))
    return re.compile(
        rf"^\s*(?:from|import)\s+apps\.(?P<mod>(?:{alternation})\b[\w.]*)"
    )
