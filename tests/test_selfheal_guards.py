"""selfheal f1 drift-locks (design §3-J): gitignore guard, invisible-Unicode
scanner, settings/hooks owner-sha lock."""

from __future__ import annotations

import subprocess

from tests.boundary_helpers import _REPO_ROOT


def test_compact_snapshots_dir_is_gitignored_and_untracked() -> None:
    gitignore = (_REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "docs/compact-snapshots/" in gitignore.splitlines()
    assert "tooling/selfheal/backups/" in gitignore.splitlines()
    tracked = subprocess.run(
        ["git", "ls-files", "docs/compact-snapshots"],
        cwd=_REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert tracked == "", f"tracked snapshot files: {tracked}"
