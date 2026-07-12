"""One git runner for the dry tooling (dry-3-fix №9).

A nonzero exit yields None; callers print their own honest degradation ONCE —
never a plausible default that reads like a real measurement.
"""

import subprocess
from pathlib import Path


def run_git(repo_root: Path, *args: str) -> str | None:
    """Stdout of ``git -C repo_root *args``; None on any nonzero exit."""
    proc = subprocess.run(
        ["git", "-C", str(repo_root), *args],
        capture_output=True,
        text=True,
    )
    return proc.stdout if proc.returncode == 0 else None


def short_sha(repo_root: Path) -> str:
    """HEAD's short sha for generated headers; ``0000000`` when git fails.

    The placeholder is safe ONLY because every caller announces git
    unavailability separately (this module's docstring rule) — never let it
    read as a real sha in a surface that has not printed the degradation.
    """
    return (run_git(repo_root, "rev-parse", "--short", "HEAD") or "").strip() or (
        "0000000"
    )
