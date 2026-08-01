"""Drift-lock: ONE boundary definition (primary-and-transition §4.2 / grill G7).

The cycle's program-authority boundary is `compute_primaries`. A second
accepted-analysis counter — in a gate, a render or the coming lab-topic-dialog
block E — would drift from it within one phase, which is exactly the failure
this lock exists to prevent.
"""

from __future__ import annotations

from pathlib import Path

from tests.boundary_helpers import iter_repo_files

_GATE_SITES = (
    "apps/potential/mcp_producer_tools.py",
    "apps/potential/services/advisor_context.py",
)

# The three modules that legitimately name the event: its vocabulary, the ONE
# fold that reads it, and the adapter that writes it.
_BOUNDARY_HOMES = ("enums.py", "primaries.py", "lab_sink.py")


def test_every_gate_reads_the_named_fold() -> None:
    for rel in _GATE_SITES:
        src = Path(rel).read_text(encoding="utf-8")
        assert "compute_primaries" in src, rel


def test_only_the_fold_reads_the_boundary_event() -> None:
    # ANALYSIS_ACCEPTED is written by the sink and read by compute_primaries —
    # nobody else may fold it into a private counter.
    offenders = [
        str(p)
        for p in iter_repo_files(suffix=".py", under="apps")
        if "ANALYSIS_ACCEPTED" in p.read_text(encoding="utf-8")
        and p.name not in _BOUNDARY_HOMES
    ]
    assert offenders == [], (
        "a second reader of the boundary event — read compute_primaries "
        "instead: " + ", ".join(offenders)
    )
