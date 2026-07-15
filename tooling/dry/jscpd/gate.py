"""jscpd gate — path+content-addressed baseline ratchet + union-find clone classes.

Reads a jscpd JSON report (produced by check.sh with ``--absolute``) and keys each
duplicate pair line-free: every side becomes ``(repo-relative path, sha256 of the
whitespace-stripped BYTE slice)`` — ``startLoc.position`` is a byte offset, so the
slice is Cyrillic-safe — and the pair fingerprint is the sorted join of both sides.
The key therefore encodes the file PATH as well as the content: moving a baselined
clone to a different path diverges its fingerprint (the old entry heals out, the
moved copy reds as new). The set is diffed against ``tooling/dry/baseline.json``:
new fingerprints are RED, healed entries auto-shrink out (one-way ratchet — the gate
never adds), old debt never blocks. A scan that yields 0 pairs while the baseline is
non-empty is treated as a broken radar (RED, baseline left intact), never as a mass
heal. Clone classes come from union-find over locations; a class with ≥3 distinct
locations prints as a rule-of-three candidate (report-only).
"""

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict, cast

from tooling.dry.common.paths import REPO_ROOT
from tooling.dry.common.ratchet import (
    load_json_baseline,
    refuse_existing_snapshot,
    write_json_baseline,
)

_WHITESPACE = b" \t\r\n\x0b\x0c"
_DEFAULT_BASELINE = REPO_ROOT / "tooling/dry/baseline.json"
_SCHEMA = 1


class _Loc(TypedDict):
    line: int
    column: int
    position: int


class _Side(TypedDict):
    name: str
    start: int
    end: int
    startLoc: _Loc
    endLoc: _Loc


class Pair(TypedDict):
    firstFile: _Side
    secondFile: _Side


@dataclass(frozen=True, slots=True)
class CloneLocation:
    """One side of a clone pair, line-granular (union-find node)."""

    file: str
    start: int
    end: int


def _rel(name: str, repo_root: Path) -> str:
    path = Path(name)
    if path.is_absolute():
        return path.relative_to(repo_root).as_posix()
    return path.as_posix()


def _side_key(side: _Side, repo_root: Path) -> tuple[str, str]:
    rel = _rel(side["name"], repo_root)
    file_bytes = (repo_root / rel).read_bytes()
    byte_slice = file_bytes[side["startLoc"]["position"] : side["endLoc"]["position"]]
    digest = hashlib.sha256(byte_slice.translate(None, delete=_WHITESPACE)).hexdigest()
    return rel, digest


def fingerprint(pair: Pair, repo_root: Path) -> str:
    """Path+content-addressed, order-free pair key — line numbers never enter it.

    Each side is ``(repo-relative path, sha256 of whitespace-stripped byte slice)``;
    the key is the sorted join, so a whitespace-only reformat keeps it stable but a
    file move diverges it.
    """
    sides = sorted(
        (
            _side_key(pair["firstFile"], repo_root),
            _side_key(pair["secondFile"], repo_root),
        )
    )
    return "|".join(f"{path}@{digest}" for path, digest in sides)


def _canonical_locations(
    locations: set[CloneLocation],
) -> dict[CloneLocation, CloneLocation]:
    """Per file, merge transitively-overlapping intervals into one canonical node."""
    canon: dict[CloneLocation, CloneLocation] = {}
    by_file: dict[str, list[CloneLocation]] = {}
    for loc in locations:
        by_file.setdefault(loc.file, []).append(loc)
    for file, locs in by_file.items():
        merged: list[tuple[int, int, list[CloneLocation]]] = []
        for loc in sorted(locs, key=lambda location: location.start):
            if merged and loc.start <= merged[-1][1]:
                start, end, members = merged[-1]
                merged[-1] = (start, max(end, loc.end), [*members, loc])
            else:
                merged.append((loc.start, loc.end, [loc]))
        for start, end, members in merged:
            node = CloneLocation(file, start, end)
            for member in members:
                canon[member] = node
    return canon


def _location(side: _Side) -> CloneLocation:
    return CloneLocation(side["name"], side["startLoc"]["line"], side["endLoc"]["line"])


def clone_classes(pairs: list[Pair]) -> list[frozenset[CloneLocation]]:
    """Union-find over locations; class = distinct canonical locations."""
    locations = {
        _location(side)
        for pair in pairs
        for side in (pair["firstFile"], pair["secondFile"])
    }
    canon = _canonical_locations(locations)
    parent: dict[CloneLocation, CloneLocation] = {n: n for n in canon.values()}

    def find(node: CloneLocation) -> CloneLocation:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for pair in pairs:
        first = find(canon[_location(pair["firstFile"])])
        second = find(canon[_location(pair["secondFile"])])
        if first != second:
            parent[first] = second
    classes: dict[CloneLocation, set[CloneLocation]] = {}
    for node in parent:
        classes.setdefault(find(node), set()).add(node)
    return [frozenset(members) for members in classes.values()]


def _load_baseline(baseline_path: Path) -> dict[str, dict[str, str]] | None:
    try:
        data = load_json_baseline(baseline_path, schema=_SCHEMA)
    except ValueError:  # unknown schema → RED rebaseline event at the caller
        return None
    return cast("dict[str, dict[str, str]]", data["entries"])


def _write_baseline(baseline_path: Path, entries: dict[str, dict[str, str]]) -> None:
    write_json_baseline(
        baseline_path,
        {"schema": _SCHEMA, "entries": dict(sorted(entries.items()))},
        ensure_ascii=False,
    )


def _print_new(pairs: list[Pair], fresh: set[str], repo_root: Path) -> None:
    for pair in pairs:
        if fingerprint(pair, repo_root) not in fresh:
            continue
        first, second = pair["firstFile"], pair["secondFile"]
        print(
            f"  NEW clone: {_rel(first['name'], repo_root)}:"
            f"{first['start']}-{first['end']} == "
            f"{_rel(second['name'], repo_root)}:{second['start']}-{second['end']}"
        )


def apply_gate(pairs: list[Pair], baseline_path: Path, repo_root: Path) -> int:
    """Diff report fingerprints against the baseline; shrink-only ratchet."""
    entries = _load_baseline(baseline_path)
    if entries is None:
        print("jscpd gate: RED — unknown baseline schema (rebaseline event)")
        return 1
    if not pairs and entries:
        # 0 pairs against a non-empty baseline is not a mass heal — it is a broken
        # radar (jscpd version/config/ignore-glob drift, or apps/libs moved so the
        # scan roots miss the tree). Red WITHOUT rewriting, so the baseline survives.
        print(
            f"jscpd gate: RED — 0 pairs scanned but baseline has {len(entries)} "
            "entries; the radar is likely broken. Baseline left intact."
        )
        return 1
    current = {fingerprint(pair, repo_root) for pair in pairs}
    fresh = current - entries.keys()
    healed = entries.keys() - current
    if healed:
        _write_baseline(
            baseline_path, {k: v for k, v in entries.items() if k not in healed}
        )
    candidates = [c for c in clone_classes(pairs) if len(c) >= 3]
    if candidates:
        print("== rule-of-three candidates ==")
        for members in candidates:
            for loc in sorted(members, key=lambda m: (m.file, m.start)):
                print(f"  {_rel(loc.file, repo_root)}:{loc.start}-{loc.end}")
            print("  --")
    print(
        f"jscpd gate: {len(pairs)} pairs, {len(fresh)} new, "
        f"{len(healed)} healed (shrunk), {len(candidates)} rule-of-three candidates"
    )
    if fresh:
        _print_new(pairs, fresh, repo_root)
        return 1
    return 0


def _snapshot(pairs: list[Pair], baseline_path: Path, repo_root: Path) -> int:
    if refuse_existing_snapshot(baseline_path, "jscpd gate"):
        return 1
    entries: dict[str, dict[str, str]] = {
        fingerprint(pair, repo_root): {} for pair in pairs
    }
    _write_baseline(baseline_path, entries)
    print(f"snapshot written: {len(entries)} entries")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--baseline", type=Path, default=_DEFAULT_BASELINE)
    parser.add_argument("--snapshot", action="store_true")
    args = parser.parse_args(argv)
    repo_root = REPO_ROOT
    report = json.loads(args.report.read_text(encoding="utf-8"))
    duplicates = report.get("duplicates") if isinstance(report, dict) else None
    if not isinstance(duplicates, list):
        # Shape floor at the trust boundary (casts owner-pinned): a report
        # without a 'duplicates' list must RED here, never crash deeper in.
        print("jscpd gate: RED — malformed report (no 'duplicates' list)")
        return 1
    pairs: list[Pair] = duplicates
    if args.snapshot:
        return _snapshot(pairs, args.baseline, repo_root)
    return apply_gate(pairs, args.baseline, repo_root)


if __name__ == "__main__":
    sys.exit(main())
