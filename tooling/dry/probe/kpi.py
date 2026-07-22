"""Probe KPI counters — machine-printed cumulative numbers.

``kpi.json`` rides the working commit: ``reuse_probe`` bumps ``runs`` on every
invocation (accepted lockfile behaviour); Post-work records the radar-vs-probe
cross-check via ``record hit|miss`` (dev-post-work step 3). ``print`` never
writes — a check must not mutate state. The miss date comes from
``git log -1 --format=%as HEAD`` — deterministic, never the wall clock.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Literal, TypedDict

from tooling.dry.common.git import run_git
from tooling.dry.common.paths import REPO_ROOT

_DEFAULT_KPI = Path(__file__).resolve().parent / "kpi.json"
_OUTCOMES = ("hit", "miss")


class _KpiData(TypedDict):
    """The kpi.json shape (schema 1)."""

    schema: int
    runs: int
    hits: int
    misses: int
    last_miss: str | None


def _load(path: Path) -> _KpiData:
    data: _KpiData = json.loads(path.read_text(encoding="utf-8"))
    if data["schema"] != 1:
        raise ValueError(f"unknown kpi schema: {data['schema']!r}")
    return data


def _write(path: Path, data: _KpiData) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def bump_runs(path: Path) -> None:
    """Increment the runs counter (called by every reuse_probe invocation)."""
    data = _load(path)
    data["runs"] += 1
    _write(path, data)


def record(path: Path, outcome: Literal["hit", "miss"], miss_date: str | None) -> None:
    """Count one Post-work cross-check outcome; a miss stamps its date."""
    if outcome not in _OUTCOMES:
        raise ValueError(f"unknown KPI outcome: {outcome!r} (hit|miss)")
    data = _load(path)
    if outcome == "hit":
        data["hits"] += 1
    else:
        data["misses"] += 1
        data["last_miss"] = miss_date
    _write(path, data)


def summary_line(path: Path) -> str:
    """One printable line with every cumulative counter."""
    data = _load(path)
    last_miss = data["last_miss"] or "never"
    return (
        f"probe runs {data['runs']} · hits {data['hits']}"
        f" · misses {data['misses']} · last miss {last_miss}"
    )


def _head_commit_date(repo_root: Path = REPO_ROOT) -> str:
    out = run_git(repo_root, "log", "-1", "--format=%as", "HEAD")
    return out.strip() if out is not None else "unknown"


def main(argv: list[str] | None = None) -> int:
    """CLI: print or record the probe KPI counters."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["record", "print"])
    parser.add_argument("outcome", nargs="?", choices=list(_OUTCOMES))
    parser.add_argument("--note", default=None)
    parser.add_argument("--kpi", type=Path, default=_DEFAULT_KPI)
    args = parser.parse_args(argv)
    if args.mode == "print":
        print(summary_line(args.kpi))
        return 0
    if args.outcome is None:
        parser.error("record needs an outcome: hit|miss")
    outcome: Literal["hit", "miss"] = args.outcome
    record(
        args.kpi,
        outcome,
        miss_date=_head_commit_date() if outcome == "miss" else None,
    )
    if args.note:
        print(
            f"note (NOT stored — R2 pin): {args.note}\n"
            "reminder: journal the probe-miss now: uv run python -m "
            "tooling.selfheal.journal --trigger plan-blindspot --evidence '<pair>'"
        )
    print(summary_line(args.kpi))
    return 0


if __name__ == "__main__":
    sys.exit(main())
