"""selfheal f1 drift-locks (design §3-J): gitignore guard, invisible-Unicode
scanner, settings/hooks owner-sha lock."""

from __future__ import annotations

import subprocess
from pathlib import Path

from tests.boundary_helpers import _REPO_ROOT, iter_repo_files
from tooling.selfheal.sanitize import find_invisible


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


def test_estate_has_no_invisible_unicode(tmp_path: Path) -> None:
    # Non-vacuity: the detector fires on a poisoned synthetic file.
    poisoned = tmp_path / "x.md"
    poisoned.write_text("hello​world", encoding="utf-8")
    assert find_invisible(poisoned.read_text(encoding="utf-8"))

    offenders: list[str] = []
    for area in (".claude", "ai"):
        for path in iter_repo_files(under=area):
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue  # binary or unreadable — not an instruction file
            hits = find_invisible(text)
            if hits:
                offenders.append(f"{path}: {sorted({h.codepoint for h in hits})}")
    assert offenders == [], (
        "invisible/trick Unicode inside the instruction estate (D29-C2) — "
        "strip it or, for a PROVEN-legit emoji ZWJ sequence, extend the "
        f"sanitize allowlist with owner sign-off: {offenders}"
    )
