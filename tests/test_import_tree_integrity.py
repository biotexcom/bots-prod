"""Production imports resolve to THIS tree (fix-6 Post-work, 2026-07-28).

The venv's editable install pins the MAIN checkout on sys.path, so a worktree's
pytest imported the OTHER tree's production code while collecting THIS tree's
tests — a green suite that half-tested foreign code. Found by a mutation probe:
a syntax-broken `libs/llm/hooks/claim_guard.py` in the worktree still ran 39/39
green. `tests/conftest.py` now prepends its own repo root; this test is the
guard that keeps that promise.
"""

from __future__ import annotations

from pathlib import Path


def test_production_imports_resolve_to_this_tree() -> None:
    import apps
    import libs

    here = Path(__file__).resolve().parent.parent
    for pkg in (libs, apps):
        pkg_file = pkg.__file__
        assert pkg_file is not None
        root = Path(pkg_file).resolve().parent.parent
        assert root == here, (
            f"`{pkg.__name__}` imports from {root}, but the tests live in "
            f"{here} — the conftest sys.path guard is broken and this suite "
            "is testing ANOTHER tree's code"
        )
