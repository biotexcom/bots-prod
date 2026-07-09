"""ast-grep canary fixture — the dry-canary rule MUST always match the call below.

Never imported by anything; exists only so a scan reporting zero canary
findings proves the harness is broken (wrong CWD, config typo, gitignored
walk), never a clean repo. MUST stay git-tracked: ast-grep's walker
respects .gitignore.
"""


def dry_canary_marker(*args: object) -> None:
    """Exists so the module-level call below is a real, matchable call."""


dry_canary_marker("dry-canary")
