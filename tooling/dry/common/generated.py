"""Generated-file marker + volatile-line-free compare helpers (dry-3-fix №16)."""

from pathlib import Path

GENERATED_MARKER = "<!-- generated:"


def generated_line(sha: str, extra: str = "") -> str:
    """The volatile header line for a generated artifact."""
    return f"{GENERATED_MARKER} {sha}{extra} -->"


def comparable_lines(text: str) -> list[str]:
    """Text lines minus the volatile ``<!-- generated:`` header."""
    return [line for line in text.splitlines() if not line.startswith(GENERATED_MARKER)]


def check_generated(fresh: str, on_disk: str) -> bool:
    """True when fresh and on-disk match, ignoring the volatile header line."""
    return comparable_lines(fresh) == comparable_lines(on_disk)


def report_check(tool: str, path: Path, fresh: str) -> int:
    """The shared ``--check`` verdict: exit code + one printed line.

    RED (1) when the generated artifact is missing or drifted from a fresh
    render (hand edit or stale regen); OK (0) otherwise.
    """
    if not path.exists():
        print(f"{tool} --check: RED — {path} missing")
        return 1
    if not check_generated(fresh, path.read_text(encoding="utf-8")):
        print(f"{tool} --check: RED — drifted (hand edit or stale regen)")
        return 1
    print(f"{tool} --check: OK")
    return 0
