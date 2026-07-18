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
import subprocess
from functools import cache
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent


@cache
def _git_visible_files() -> tuple[Path, ...]:
    """Absolute paths of every file GIT sees: tracked + untracked-not-ignored.

    `--others --exclude-standard` keeps brand-new (not yet committed) files
    visible to drift-locks while everything gitignored — reviewer worktree
    copies under `.claude/worktrees/`, `others/`, venvs — is excluded by
    construction. The `is_file()` filter drops staged-but-deleted entries.
    """
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=_REPO_ROOT,
        capture_output=True,
        check=True,
        text=True,
    ).stdout
    return tuple(
        sorted(
            path
            for name in out.split("\0")
            if name and (path := _REPO_ROOT / name).is_file()
        )
    )


def iter_repo_files(*, suffix: str = "", under: str = "") -> tuple[Path, ...]:
    """Repo files by GIT's definition — the only sanctioned repo-wide walk.

    A raw filesystem walk (`rglob` from the repo root) also scans gitignored
    junk and phantom-REDs on a leftover reviewer worktree copy (a full second
    checkout of the repo). `suffix` filters by file ending (".py"); `under`
    by repo-relative prefix ("apps/potential").
    """
    files = _git_visible_files()
    if suffix:
        files = tuple(p for p in files if p.name.endswith(suffix))
    if under:
        prefix = _REPO_ROOT / under
        files = tuple(p for p in files if p.is_relative_to(prefix))
    return files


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
