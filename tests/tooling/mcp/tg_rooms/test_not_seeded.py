"""`tooling/mcp/**` is invisible to the repair machine (plan T18 DoD, queue §5a).

The selfheal seeder registers one artifact per top-level `tooling/` dir, and a
registered artifact is one an unattended run may repair. These servers hold an
MTProto session and a production bot token: they can create supergroups, kick
people and rewrite prod rows. So they get no artifact row — the owner invokes
them by hand and changes them by hand.
"""

from __future__ import annotations

from pathlib import Path

from tests.boundary_helpers import iter_repo_files
from tooling.selfheal.seed_estate import _UNSEEDED_TOOL_DIRS, _tool_seeds

_REPO_ROOT = Path(__file__).resolve().parents[4]


def test_the_mcp_home_gets_no_artifact_row() -> None:
    paths = {seed.path for seed in _tool_seeds(_REPO_ROOT)}
    assert "tooling/mcp" not in paths


def test_the_ordinary_tooling_still_is_seeded() -> None:
    # The exclusion must stay narrow: dry is still repairable.
    paths = {seed.path for seed in _tool_seeds(_REPO_ROOT)}
    assert "tooling/dry" in paths


def test_the_exclusion_names_both_the_engine_and_the_mcp() -> None:
    assert {"selfheal", "mcp"} <= set(_UNSEEDED_TOOL_DIRS)


def test_no_committed_mcp_registration_file() -> None:
    # Registration is LOCAL scope only (~/.claude.json) — a committed .mcp.json
    # would hand every clone a server pointed at somebody else's environment.
    tracked = iter_repo_files(under="tooling/mcp")
    assert not [p for p in tracked if p.name == ".mcp.json"]
    assert not [
        p
        for p in tracked
        if p.name.endswith(".py") and ".mcp.json" in p.read_text(encoding="utf-8")
    ]
