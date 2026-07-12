"""Shared repo-root and tree-walk helpers for the dry tooling (dry-3-fix №16)."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCAN_ROOTS = ("apps", "libs")


def python_files(root: Path, tops: tuple[str, ...] = SCAN_ROOTS) -> list[Path]:
    """Sorted *.py under the given top dirs, __pycache__ excluded."""
    files: list[Path] = []
    for top in tops:
        base = root / top
        if not base.is_dir():
            continue
        files += [
            p for p in sorted(base.rglob("*.py")) if "__pycache__" not in p.parts
        ]
    return files


def module_for_path(rel: str) -> str:
    """``apps/x/y.py`` -> ``apps.x.y``."""
    return rel.removesuffix(".py").replace("/", ".")


def path_for_module(module: str) -> str:
    """``apps.x.y`` -> ``apps/x/y.py``."""
    return module.replace(".", "/") + ".py"
