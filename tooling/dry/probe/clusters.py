"""jscpd pairs → duplicate FAMILIES for the design-time probe report.

No off-the-shelf pairs→families tool exists (verified 2026-07-10) — this
composes the in-house union-find from ``tooling/dry/jscpd/gate.py`` on
purpose, never a second implementation. jscpd-server MCP NOT adopted — 4.2.5
engine skew vs the pinned 5.x. The jscpd version has ONE pin:
``JSCPD_VERSION=`` in check.sh, read at runtime by ``jscpd_version``
(shape-locked in tests/tooling/dry/test_probe_clusters.py). ``run_radar``
mirrors check.sh's proven invocation; its unavailability path is suite-driven,
the npx happy path is not — the suite drives ``families`` with constructed
pairs.
"""

import json
import re
import subprocess
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from tooling.dry.common.paths import REPO_ROOT
from tooling.dry.jscpd.gate import CloneLocation, Pair, clone_classes

_VERSION_RE = re.compile(r'^JSCPD_VERSION="([^"]+)"', re.MULTILINE)
_CHECK_SH = REPO_ROOT / "tooling/dry/check.sh"


@dataclass(frozen=True, slots=True)
class RadarResult:
    """Radar outcome — pairs, or None with the reason it was unavailable (№6)."""

    pairs: list[Pair] | None
    note: str | None


@dataclass(frozen=True, slots=True)
class Family:
    """One clone class: every location of one duplicated block."""

    locations: tuple[CloneLocation, ...]
    in_area: bool


def jscpd_version(check_sh: Path) -> str:
    """The single pinned jscpd version, extracted from check.sh at runtime."""
    match = _VERSION_RE.search(check_sh.read_text(encoding="utf-8"))
    if match is None:
        raise ValueError(f"JSCPD_VERSION pin not found in {check_sh}")
    return match.group(1)


def _in_area(locations: Sequence[CloneLocation], areas: Sequence[str]) -> bool:
    if not areas:
        return True
    return any(loc.file.startswith(area) for loc in locations for area in areas)


def families(pairs: list[Pair], areas: Sequence[str]) -> tuple[Family, ...]:
    """Union-find clone classes (composed from gate.clone_classes), area-tagged."""
    result = []
    for members in clone_classes(pairs):
        locations = tuple(sorted(members, key=lambda m: (m.file, m.start)))
        result.append(Family(locations=locations, in_area=_in_area(locations, areas)))
    return tuple(
        sorted(result, key=lambda f: (f.locations[0].file, f.locations[0].start))
    )


def run_radar(repo_root: Path) -> RadarResult:
    """jscpd run mirroring check.sh — unavailability is a RESULT, never a raise.

    A nonzero rc WITH a report stays legal (jscpd exits 1 on found clones);
    a missing npx / report / key degrades to ``RadarResult(None, <reason>)``
    so the probe keeps its exit-0 contract (№6).
    """
    version = jscpd_version(_CHECK_SH)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run(
                [
                    "npx",
                    "-y",
                    f"jscpd@{version}",
                    "apps",
                    "libs",
                    "--absolute",
                    "--config",
                    "tooling/dry/jscpd/config.json",
                    "--reporters",
                    "json",
                    "--silent",
                    "--no-tips",
                    "--output",
                    tmp,
                ],
                cwd=repo_root,
                check=False,  # jscpd exits nonzero on found clones — report wanted
                capture_output=True,
                text=True,
            )
            report_path = Path(tmp) / "jscpd-report.json"
            if not report_path.exists():
                stderr_lines = (proc.stderr or "").strip().splitlines()
                note = (
                    stderr_lines[0]
                    if stderr_lines
                    else f"jscpd exited {proc.returncode} with no report"
                )
                return RadarResult(pairs=None, note=note)
            report = json.loads(report_path.read_text(encoding="utf-8"))
            duplicates = report.get("duplicates") if isinstance(report, dict) else None
            if not isinstance(duplicates, list):
                # Shape floor: a parseable report without a 'duplicates' list
                # degrades like any other malformed report (№6).
                return RadarResult(
                    pairs=None, note="malformed report: no 'duplicates' list"
                )
            pairs: list[Pair] = duplicates
    except (OSError, json.JSONDecodeError, KeyError) as exc:
        # OSError covers the missing-npx FileNotFoundError
        return RadarResult(pairs=None, note=str(exc))
    return RadarResult(pairs=pairs, note=None)


def render_report(fams: Sequence[Family], areas: Sequence[str]) -> str:
    """The probe's duplicate-families section, extraction moments flagged."""
    in_area = [f for f in fams if f.in_area]
    title = (
        f"families in your area: {len(in_area)} (repo total: {len(fams)})"
        if areas
        else f"repo-wide duplicate families: {len(fams)}"  # honest without areas (№13)
    )
    lines = [title]
    for family in in_area:
        for loc in family.locations:
            lines.append(f"  {loc.file}:{loc.start}-{loc.end}")
        size = len(family.locations)  # every family has >= 2 locations
        lines.append(
            f"  family of {size} + your design adds the {size + 1}th instance"
            " → extraction moment"
        )
        lines.append("  --")
    return "\n".join(lines)
