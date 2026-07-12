"""Generator for docs/system/dry-registry.md — the consumer registry.

Builds the real import graph with grimp, then emits one row per counted-zone
module (libs + apps/*/common) plus every module keyed by a `dry`-skill card,
with consumer counts, consuming projects, and ladder level. Also lists ladder
candidates: ⬇️ demote (libs module consumed by exactly one project — report-only)
and ⬆️ promote-to-common (feature module imported by ≥3 same-project modules
outside its feature package). Regen runs inside check.sh (lockfile behaviour) —
this script always exits 0; drift-lock 3 checks structure, never freshness.
"""

import argparse
import sys
from ast import get_docstring, parse
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

import grimp

from tooling.dry.common.generated import check_generated
from tooling.dry.common.paths import REPO_ROOT, path_for_module
from tooling.dry.registry.cards import parse_cards
from tooling.dry.registry.config import (
    MISSING_CARD_ALLOWLIST,
    public_libs_modules,
    zone_modules,
)

_OUTPUT = REPO_ROOT / "docs/system/dry-registry.md"
_SKILL_DIR = REPO_ROOT / ".claude/skills/dry"
_PROMOTE_MIN_IMPORTERS = 3


class LadderLevel(StrEnum):
    """Where a component sits on the reuse ladder."""

    FEATURE = "feature"
    COMMON = "common"
    LIBS = "libs"


@dataclass(frozen=True, slots=True)
class RegistryRow:
    """One generated registry table row."""

    key: str
    path: str
    one_liner: str
    consumers: int
    projects: tuple[str, ...]
    level: LadderLevel


def level_for(module: str) -> LadderLevel:
    if module.startswith("libs."):
        return LadderLevel.LIBS
    parts = module.split(".")
    if len(parts) > 2 and parts[0] == "apps" and parts[2] == "common":
        return LadderLevel.COMMON
    return LadderLevel.FEATURE


def one_liner(py_file: Path) -> str:
    docstring = get_docstring(parse(py_file.read_text(encoding="utf-8")))
    if not docstring:
        return "(no docstring)"
    return docstring.splitlines()[0].strip()


def _project_of(module: str) -> str:
    if module.startswith("apps."):
        return ".".join(module.split(".")[:2])
    return "libs"


def demote_candidates(rows: dict[str, set[str]]) -> tuple[str, ...]:
    """libs modules whose consumers all live in exactly ONE apps project."""
    return tuple(
        sorted(
            module
            for module, projects in rows.items()
            if level_for(module) is LadderLevel.LIBS
            and len(projects) == 1
            and next(iter(projects)).startswith("apps.")
        )
    )


def promote_candidates(graph: grimp.ImportGraph) -> tuple[str, ...]:
    """Feature modules imported by ≥3 same-project modules outside their feature."""
    candidates: list[str] = []
    for module in sorted(graph.modules):
        parts = module.split(".")
        if len(parts) < 4 or parts[0] != "apps" or parts[2] != "features":
            continue
        feature_prefix = ".".join(parts[:4])
        project_prefix = f"{parts[0]}.{parts[1]}."
        outside = {
            importer
            for importer in graph.find_modules_that_directly_import(module)
            if importer.startswith(project_prefix)
            and not importer.startswith(f"{feature_prefix}.")
            and ".".join(importer.split(".")[:4]) != feature_prefix
        }
        if len(outside) >= _PROMOTE_MIN_IMPORTERS:
            candidates.append(module)
    return tuple(candidates)


def build_rows(
    graph: grimp.ImportGraph, root: Path, keys: tuple[str, ...]
) -> tuple[RegistryRow, ...]:
    rows: list[RegistryRow] = []
    for key in sorted(set(keys)):
        importers = (
            graph.find_modules_that_directly_import(key)
            if key in graph.modules
            else set()
        )
        path = path_for_module(key)
        source = root / path
        rows.append(
            RegistryRow(
                key=key,
                path=path,
                one_liner=one_liner(source) if source.exists() else "(module gone)",
                consumers=len(importers),
                projects=tuple(sorted({_project_of(i) for i in importers})),
                level=level_for(key),
            )
        )
    return tuple(rows)


def _consumer_projects(graph: grimp.ImportGraph) -> dict[str, set[str]]:
    projects: dict[str, set[str]] = {}
    for module in graph.modules:
        if _project_of(module) != "libs":
            continue
        importers = graph.find_modules_that_directly_import(module)
        if importers:
            projects[module] = {_project_of(i) for i in importers}
    return projects


def _render(
    rows: tuple[RegistryRow, ...],
    demote: tuple[str, ...],
    promote: tuple[str, ...],
    libs_without_cards: tuple[str, ...],
    common_without_cards: tuple[str, ...],
) -> str:
    lines = [
        "# DRY registry — generated",
        "<!-- DO NOT EDIT BY HAND — regenerated each Post-work by"
        " tooling/dry/registry/build_registry.py -->",
        "",
        "| component | path | description | consumers | projects | level |",
        "|---|---|---|---|---|---|",
    ]
    for row in rows:
        description = row.one_liner.replace("|", "·")
        projects = ", ".join(row.projects) or "—"
        lines.append(
            f"| `{row.key}` | `{row.path}` | {description} "
            f"| {row.consumers} | {projects} | {row.level} |"
        )
    lines += ["", "## Ladder candidates", "", "### ⬇️ demote"]
    lines += [f"- `{m}`" for m in demote] or ["- (none)"]
    lines += ["", "### ⬆️ promote-to-common"]
    lines += [f"- `{m}`" for m in promote] or ["- (none)"]
    lines += ["", "## Modules without cards", "", "### libs (lock 2 — allowlist)"]
    lines += [f"- `{m}`" for m in libs_without_cards] or ["- (none)"]
    lines += ["", "### apps/*/common (report-only)"]
    lines += [f"- `{m}`" for m in common_without_cards] or ["- (none)"]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    # no --root: grimp walks the real repo by construction (importable packages)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    graph = grimp.build_graph("apps", "libs")
    carded = {card.key for card in parse_cards(_SKILL_DIR)}
    zone = zone_modules(REPO_ROOT)
    keys = tuple(set(zone) | carded)
    rows = build_rows(graph, REPO_ROOT, keys)
    demote = demote_candidates(_consumer_projects(graph))
    promote = promote_candidates(graph)
    public_libs = public_libs_modules(REPO_ROOT)
    libs_without_cards = tuple(m for m in public_libs if m not in carded)
    common_without_cards = tuple(
        m for m in zone if not m.startswith("libs.") and m not in carded
    )
    fresh = _render(rows, demote, promote, libs_without_cards, common_without_cards)
    if args.check:
        if not _OUTPUT.exists():
            print(f"registry --check: RED — {_OUTPUT} missing")
            return 1
        if not check_generated(fresh, _OUTPUT.read_text(encoding="utf-8")):
            print("registry --check: RED — drifted (hand edit or stale regen)")
            return 1
        print("registry --check: OK")
        return 0
    _OUTPUT.write_text(fresh, encoding="utf-8")
    stale_allowlist = MISSING_CARD_ALLOWLIST & carded
    if stale_allowlist:
        print(f"registry: WARNING stale allowlist entries: {sorted(stale_allowlist)}")
    print(
        f"registry: {len(rows)} rows, {len(demote)} demote candidates, "
        f"{len(promote)} promote candidates"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
