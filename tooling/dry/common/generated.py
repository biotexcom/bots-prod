"""Generated-file marker + volatile-line-free compare helpers (dry-3-fix №16)."""

GENERATED_MARKER = "<!-- generated:"


def generated_line(sha: str, extra: str = "") -> str:
    """The volatile header line for a generated artifact."""
    return f"{GENERATED_MARKER} {sha}{extra} -->"


def comparable_lines(text: str) -> list[str]:
    """Text lines minus the volatile ``<!-- generated:`` header (C4)."""
    return [
        line for line in text.splitlines() if not line.startswith(GENERATED_MARKER)
    ]


def check_generated(fresh: str, on_disk: str) -> bool:
    """True when fresh and on-disk match, ignoring the volatile header line."""
    return comparable_lines(fresh) == comparable_lines(on_disk)
