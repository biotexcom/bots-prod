"""jscpd pairs → duplicate FAMILIES for the design-time probe report.

No off-the-shelf pairs→families tool exists (verified 2026-07-10) — this
composes the in-house union-find from ``tooling/dry/jscpd/gate.py`` on
purpose, never a second implementation. jscpd-server MCP NOT adopted — 4.2.5
engine skew vs the pinned 5.x (review M2). The jscpd version has ONE pin:
``JSCPD_VERSION=`` in check.sh, read at runtime by ``jscpd_version`` (§4.4).
``run_radar`` stays a thin untested wrapper mirroring check.sh's proven
invocation (C7) — the suite drives ``families`` with constructed pairs.
"""

import json
import re
import subprocess
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from tooling.dry.common.paths import REPO_ROOT
from tooling.dry.jscpd.gate import CloneLocation, _Pair, clone_classes

_VERSION_RE = re.compile(r'^JSCPD_VERSION="([^"]+)"', re.MULTILINE)
_CHECK_SH = REPO_ROOT / "tooling/dry/check.sh"


@dataclass(frozen=True, slots=True)
class Family:
    """One clone class: every location of one duplicated block."""

    locations: tuple[CloneLocation, ...]
    in_area: bool


def jscpd_version(check_sh: Path) -> str:
    """The single pinned jscpd version, extracted from check.sh at runtime."""
    match = _VERSION_RE.search(check_sh.read_text())
    if match is None:
        raise ValueError(f"JSCPD_VERSION pin not found in {check_sh}")
    return match.group(1)


def _in_area(locations: Sequence[CloneLocation], areas: Sequence[str]) -> bool:
    if not areas:
        return True
    return any(loc.file.startswith(area) for loc in locations for area in areas)


def families(pairs: list[_Pair], areas: Sequence[str]) -> tuple[Family, ...]:
    """Union-find clone classes (composed from gate.clone_classes), area-tagged."""
    result = [
        Family(
            locations=tuple(sorted(members, key=lambda m: (m.file, m.start))),
            in_area=_in_area(sorted(members, key=lambda m: (m.file, m.start)), areas),
        )
        for members in clone_classes(pairs)
    ]
    return tuple(
        sorted(result, key=lambda f: (f.locations[0].file, f.locations[0].start))
    )


def run_radar(repo_root: Path) -> list[_Pair]:
    """Thin jscpd run mirroring check.sh:44-46 (needs npx; not suite-driven, C7)."""
    version = jscpd_version(_CHECK_SH)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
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
            check=False,  # jscpd exits nonzero on found clones — we want the report
            capture_output=True,
        )
        report = json.loads((Path(tmp) / "jscpd-report.json").read_text())
    pairs: list[_Pair] = report["duplicates"]
    return pairs


def render_report(fams: Sequence[Family], areas: Sequence[str]) -> str:
    """The probe's duplicate-families section, extraction moments flagged."""
    in_area = [f for f in fams if f.in_area]
    lines = [f"families in your area: {len(in_area)} (repo total: {len(fams)})"]
    for family in in_area:
        for loc in family.locations:
            lines.append(f"  {loc.file}:{loc.start}-{loc.end}")
        size = len(family.locations)
        if size >= 2:
            lines.append(
                f"  family of {size} + your design adds the {size + 1}th instance"
                " → extraction moment"
            )
        lines.append("  --")
    return "\n".join(lines)
