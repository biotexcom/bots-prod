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
