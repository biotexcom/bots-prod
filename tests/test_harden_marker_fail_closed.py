"""Guard: `require-harden-marker.sh` fails CLOSED on its OWN tool failure (repair 378).

The gate blocks unmarked edits into `.claude/{skills,commands,rules,hooks}`. Before this
guard, three of its own failure modes silently PASSED the edit it exists to block:
- empty stdin -> `jq` yielded an empty file_path -> "nothing to gate" -> exit 0;
- `grep` missing or erroring -> rc 127 / >1 read as "no match" by `|| exit 0` -> exit 0;
- `git` missing -> the path grep above died first, so the git check never ran.

A hook that opens on its own breakage is worse than no hook: the block is invisible
when it matters. Every scenario here asserts exit 2 (block); the second half asserts
the fix did not turn the gate into a brick — real passes must still pass.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_HOOK = _REPO_ROOT / ".claude/hooks/require-harden-marker.sh"
_TOOLS = ("jq", "git", "grep")


def _run(stdin: str, *, path: str | None = None) -> int:
    env = dict(os.environ)
    if path is not None:
        env["PATH"] = path
    return subprocess.run(
        ["bash", str(_HOOK)],
        input=stdin,
        text=True,
        capture_output=True,
        env=env,
        timeout=30,
    ).returncode


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    (root / ".claude/skills/s").mkdir(parents=True)
    (root / ".claude/skills/s/SKILL.md").touch()
    subprocess.run(["git", "init", "-q", str(root)], check=True, timeout=30)
    return root


def _payload(repo: Path, file_path: str) -> str:
    return json.dumps({"tool_input": {"file_path": file_path}, "cwd": str(repo)})


def _gated(repo: Path) -> str:
    return _payload(repo, str(repo / ".claude/skills/s/SKILL.md"))


def _shim(tmp_path: Path, name: str, rc: int) -> str:
    """A PATH whose `name` is a stub exiting `rc`, everything else real."""
    d = tmp_path / f"shim-{name}-{rc}"
    d.mkdir()
    stub = d / name
    stub.write_text(f"#!/bin/sh\nexit {rc}\n", encoding="utf-8")
    stub.chmod(0o755)
    return f"{d}{os.pathsep}{os.environ['PATH']}"


def _path_without(tmp_path: Path, missing: str) -> str:
    """A PATH containing every tool the hook needs EXCEPT `missing`."""
    d = tmp_path / f"without-{missing}"
    d.mkdir()
    for binary in ("bash", "cat", "sed", *_TOOLS):
        if binary == missing:
            continue
        if resolved := shutil.which(binary):
            os.symlink(resolved, d / binary)
    return str(d)


def test_empty_stdin_blocks(repo: Path) -> None:
    assert _run("") == 2, "empty hook input must BLOCK, not be read as nothing-to-gate"


def test_malformed_stdin_blocks(repo: Path) -> None:
    assert _run("not json at all") == 2


@pytest.mark.parametrize("missing", _TOOLS)
def test_a_missing_tool_blocks(repo: Path, tmp_path: Path, missing: str) -> None:
    rc = _run(_gated(repo), path=_path_without(tmp_path, missing))
    assert rc == 2, f"{missing} unavailable must BLOCK the edit, got exit {rc}"


@pytest.mark.parametrize(("tool", "rc"), [("grep", 2), ("grep", 127), ("git", 1)])
def test_a_failing_tool_blocks(repo: Path, tmp_path: Path, tool: str, rc: int) -> None:
    got = _run(_gated(repo), path=_shim(tmp_path, tool, rc))
    assert got == 2, f"{tool} exiting {rc} must BLOCK the edit, got exit {got}"


def test_gated_path_without_marker_still_blocks(repo: Path) -> None:
    assert _run(_gated(repo)) == 2


@pytest.mark.parametrize(
    "relative",
    [
        "src/module.py",  # ungated path
        ".claude/skills/dry/SKILL.md",  # owner-granted dry exemption
        "ai/surfaces/qa/CLAUDE.md",  # LLM-surface brains
    ],
)
def test_legitimate_edits_still_pass(repo: Path, relative: str) -> None:
    assert _run(_payload(repo, str(repo / relative))) == 0


def test_marker_present_passes(repo: Path) -> None:
    marker = repo / "others/harden/marker.md"
    marker.parent.mkdir(parents=True)
    # form: is part of the marker contract since lab-one (repair 425): the
    # marker must DECIDE the repair's form, and the gate checks completeness.
    marker.write_text(
        "target: x\ndocs-fetch: y\nform: test — probe proves it\n", encoding="utf-8"
    )
    assert _run(_gated(repo)) == 0


def test_payload_without_a_file_path_passes(repo: Path) -> None:
    assert _run(json.dumps({"cwd": str(repo), "tool_input": {}})) == 0
