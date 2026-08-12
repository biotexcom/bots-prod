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

Two valves keep a ROTATED fingerprint from turning into permanent false debt. A
key rotates when the phase deletes the clone's closer twin, or edits lines near
it: the content hash moves, so the SAME debt reads stale under its old key and
new under the rotated one. (1) Auto-shrink is DEFERRED on any run that reports a
new fingerprint — the stale key survives, so the rotation is still repairable on
the next run instead of being wiped on the first. (2) ``--accept-pair <key>``
(repeatable, optional ``--reason``) accepts one re-keyed pair: the key must be
present in the CURRENT scan, and the accept plus the now-stale entry's removal
land in a single write — ``baseline.json`` is never hand-edited.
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
        key = fingerprint(pair, repo_root)
        if key not in fresh:
            continue
        first, second = pair["firstFile"], pair["secondFile"]
        print(
            f"  NEW clone: {_rel(first['name'], repo_root)}:"
            f"{first['start']}-{first['end']} == "
            f"{_rel(second['name'], repo_root)}:{second['start']}-{second['end']}"
        )
        print(f"    key: {key}")
        print(f"    (rotated, not new? accept it: --accept-pair '{key}')")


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
    if healed and not fresh:
        _write_baseline(
            baseline_path, {k: v for k, v in entries.items() if k not in healed}
        )
    elif healed:
        # A stale key is frequently the PRE-rotation twin of a fingerprint this
        # very run reports as new (the phase deleted the closer copy, or edited
        # lines near it, so the content hash moved). Deleting it here would make
        # that false "new" permanent after ONE run, leaving hand-editing
        # baseline.json as the only repair. Keep it until a run is clean.
        print(
            f"jscpd gate: shrink deferred — {len(healed)} stale baseline "
            f"entr{'y' if len(healed) == 1 else 'ies'} kept while {len(fresh)} "
            "new fingerprint(s) stand; a stale key may be the pre-rotation twin "
            "of one of them. Accept those first via --accept-pair <key> (or fix "
            "the real clones); the next run with nothing new shrinks the rest."
        )
    candidates = [c for c in clone_classes(pairs) if len(c) >= 3]
    if candidates:
        print("== rule-of-three candidates ==")
        for members in candidates:
            for loc in sorted(members, key=lambda m: (m.file, m.start)):
                print(f"  {_rel(loc.file, repo_root)}:{loc.start}-{loc.end}")
            print("  --")
    shrunk = 0 if fresh else len(healed)
    print(
        f"jscpd gate: {len(pairs)} pairs, {len(fresh)} new, "
        f"{shrunk} healed (shrunk), {len(candidates)} rule-of-three candidates"
    )
    if fresh:
        _print_new(pairs, fresh, repo_root)
        return 1
    return 0


def _accept_pairs(
    pairs: list[Pair],
    baseline_path: Path,
    repo_root: Path,
    keys: list[str],
    reason: str | None,
) -> int:
    """Accept named re-keyed pairs — the mechanized form of README hatch (a).

    Same old debt under a moved fingerprint: the pair is added BY KEY instead of
    by hand-editing ``baseline.json``. Guard rails keep it from becoming a way to
    legalize new debt — every key must be present in the current scan, and the
    stale entries are dropped in the SAME write, but only once nothing new is
    left standing (otherwise another rotation would be wiped on this run).
    """
    entries = _load_baseline(baseline_path)
    if entries is None:
        print("jscpd gate: RED — unknown baseline schema (rebaseline event)")
        return 1
    current = {fingerprint(pair, repo_root) for pair in pairs}
    unknown = [key for key in keys if key not in current]
    if unknown:
        for key in unknown:
            print(f"jscpd gate: RED — --accept-pair key not in this scan: {key}")
        print(
            "  keys are the gate's own `key:` line under a NEW clone — run the "
            "gate first and copy one verbatim."
        )
        return 1
    merged = dict(entries)
    added = [key for key in keys if key not in merged]
    for key in added:
        merged[key] = {"waived": reason} if reason else {}
    stale = merged.keys() - current
    fresh_left = current - merged.keys()
    dropped = sorted(stale) if stale and not fresh_left else []
    if dropped:
        merged = {k: v for k, v in merged.items() if k not in stale}
    _write_baseline(baseline_path, merged)
    print(
        f"jscpd gate: accepted {len(added)} pair(s) "
        f"({len(keys) - len(added)} already baselined), dropped "
        f"{len(dropped)} stale entr{'y' if len(dropped) == 1 else 'ies'}"
    )
    if fresh_left:
        print(
            f"  shrink still deferred — {len(fresh_left)} new fingerprint(s) "
            "remain; accept or fix those, then a clean run shrinks the rest."
        )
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
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--snapshot",
        action="store_true",
        help=(
            "write a fresh baseline from this report; refuses while a baseline "
            "exists (rebaseline is an owner-reviewed, delete-first commit)"
        ),
    )
    mode.add_argument(
        "--accept-pair",
        action="append",
        metavar="KEY",
        default=[],
        help=(
            "accept ONE re-keyed clone pair by the `key:` the gate printed under "
            "its NEW clone line — for a fingerprint that ROTATED (its closer twin "
            "was deleted, or lines near it changed), never for real new debt. "
            "Repeatable. The key must be in the current scan; the accept and the "
            "removal of the now-stale entry land in one write, so baseline.json "
            "is never hand-edited. Note the gate also DEFERS its auto-shrink "
            "while anything is new, so the stale twin is still there to accept."
        ),
    )
    parser.add_argument(
        "--reason",
        help="`waived: <reason>` metadata stamped on each --accept-pair key",
    )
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
    if args.accept_pair:
        return _accept_pairs(
            pairs, args.baseline, repo_root, args.accept_pair, args.reason
        )
    return apply_gate(pairs, args.baseline, repo_root)


if __name__ == "__main__":
    sys.exit(main())
