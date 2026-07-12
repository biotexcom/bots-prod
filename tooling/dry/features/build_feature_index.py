"""Generator for docs/system/FEATURES.md — the one-screen feature index.

Row unit = spec FILE under docs/system/apps/** + docs/system/libs/** (m6);
every field machine-derived: name from the H1, description from the first
prose line after it (the dev-system-spec convention), date from git — an
untracked spec renders "—", never the wall clock. Description-less
specs are counted as debt and flagged inline (the counter flags,
the convention fixes forward — ZERO hand-typed overrides). Regen mode
writes and exits 0 unless the 0-row floor fires (lockfile behaviour,
staged by check.sh step 7d); ``--check`` is the determinism tooth.
"""

import argparse
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from tooling.dry.common.generated import check_generated
from tooling.dry.common.git import run_git
from tooling.dry.common.paths import REPO_ROOT

_HEADER = (
    "# FEATURES — generated, do not edit\n"
    "<!-- regenerate: uv run python -m tooling.dry.features.build_feature_index -->"
)


@dataclass(frozen=True, slots=True)
class SpecRow:
    """One feature-spec file, as one index row."""

    project: str
    name: str
    rel_path: str
    description: str | None
    last_modified: str | None  # None = untracked / git failure; renders "—"


def _spec_date(repo_root: Path, spec: Path) -> str | None:
    out = run_git(
        repo_root,
        "log",
        "-1",
        "--format=%as",
        "--",
        spec.relative_to(repo_root).as_posix(),
    )
    # git failure or untracked spec → None, never the wall clock
    return (out or "").strip() or None


def _name_of(h1: str, spec: Path) -> str:
    text = h1.removeprefix("# ").strip()
    if not text:
        return spec.stem
    if "—" in text:
        return text.split("—", 1)[1].strip()
    return text


def _description_of(lines: list[str], h1_index: int) -> str | None:
    first = next((line.strip() for line in lines[h1_index + 1 :] if line.strip()), "")
    if not first or first.startswith(("#", "|")):
        return None
    return first


def _row_for(repo_root: Path, spec: Path) -> SpecRow:
    rel = spec.relative_to(repo_root / "docs/system").as_posix()
    parts = rel.split("/")
    project = parts[1] if parts[0] == "apps" else "libs"
    lines = spec.read_text(encoding="utf-8").splitlines()
    h1_index = next((i for i, line in enumerate(lines) if line.startswith("# ")), -1)
    h1 = lines[h1_index] if h1_index >= 0 else ""
    return SpecRow(
        project=project,
        name=_name_of(h1, spec),
        rel_path=rel,
        description=_description_of(lines, h1_index) if h1_index >= 0 else None,
        last_modified=_spec_date(repo_root, spec),
    )


def collect_specs(repo_root: Path) -> tuple[SpecRow, ...]:
    """Every spec under docs/system/apps/** + docs/system/libs/**, sorted.

    Two consumers: the FEATURES.md generator AND the probe's features source
    (№17) — a parser change here can silently blind the probe; the probe
    keeps its own fixture tests.
    """
    rows: list[SpecRow] = []
    for base in (repo_root / "docs/system/apps", repo_root / "docs/system/libs"):
        if not base.is_dir():
            continue
        rows += [_row_for(repo_root, spec) for spec in sorted(base.rglob("*.md"))]
    return tuple(sorted(rows, key=lambda r: (r.project, r.name, r.rel_path)))


def render_index(rows: Sequence[SpecRow], sha: str) -> str:
    """The full FEATURES.md text: header + counts + per-project pipe tables."""
    debt = sum(1 for row in rows if row.description is None)
    lines = [
        _HEADER,
        f"<!-- generated: {sha} -->",
        f"features: {len(rows)} · specs without a description: {debt} ⚠️",
    ]
    for project in sorted({row.project for row in rows}):
        lines += [
            "",
            f"## {project}",
            "",
            "| feature | description | last modified |",
            "|---|---|---|",
        ]
        for row in rows:
            if row.project != project:
                continue
            description = row.description or "⚠️ no description"
            lines.append(
                f"| [{row.name}]({row.rel_path}) | {description}"
                f" | {row.last_modified or '—'} |"
            )
    return "\n".join(lines) + "\n"


def _short_sha(repo_root: Path) -> str:
    return (run_git(repo_root, "rev-parse", "--short", "HEAD") or "").strip() or (
        "0000000"
    )


def main(argv: list[str] | None = None) -> int:
    """CLI: regen or --check docs/system/FEATURES.md."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    repo_root: Path = args.root
    rows = collect_specs(repo_root)
    out = repo_root / "docs/system/FEATURES.md"
    fresh = render_index(rows, _short_sha(repo_root))
    if args.check:
        if not out.exists():
            print(f"feature index --check: RED — {out} missing")
            return 1
        if not check_generated(fresh, out.read_text(encoding="utf-8")):
            print("feature index --check: RED — drifted (hand edit or stale regen)")
            return 1
        print("feature index --check: OK")
        return 0
    if not rows:
        # A 0-row regen would overwrite the committed index with an empty one
        # — red and leave the file alone (№7; check.sh `set -e` propagates).
        print(
            "feature index: RED — 0 spec rows (docs/system/apps + docs/system/libs "
            "missing or empty); file untouched"
        )
        return 1
    out.write_text(fresh, encoding="utf-8")
    debt = sum(1 for row in rows if row.description is None)
    print(f"feature index: {len(rows)} rows · {debt} without a description")
    return 0


if __name__ == "__main__":
    sys.exit(main())
