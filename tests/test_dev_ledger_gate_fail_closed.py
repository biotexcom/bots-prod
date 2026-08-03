"""Guard: `.claude/hooks/dev-ledger-gate.sh` fails CLOSED on its OWN tool failure.

selfheal repair 379 (repair-48 pattern, widened). The gate reads the staged file
list through `git`; every read used to swallow git's exit status (`2>/dev/null |
grep … || true`), so a `git` that answers `rev-parse` but fails on `diff` handed
each check an EMPTY list — indistinguishable from "nothing staged" — and the gate
PASSED the very commit it exists to block. A jq/git tooling failure must block
(exit 2), never wave the commit through.

The healthy-git and non-commit legs are here too: a gate that blocks everything is not a
fix, it is a brick.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_GATE = _REPO_ROOT / ".claude/hooks/dev-ledger-gate.sh"
_REAL_GIT = shutil.which("git") or "/usr/bin/git"


def _run(cmd: list[str], cwd: Path) -> None:
    subprocess.run(cmd, cwd=cwd, check=True, capture_output=True)


def _sandbox_repo(root: Path) -> Path:
    """A repo whose staged change MUST be blocked: a doomed plan doc is deleted and the
    staged ledger carries no `citation-sweep` evidence (dev-post-work §9)."""
    (root / "docs/development/plans").mkdir(parents=True)
    (root / "docs/development/plans/doomed.md").write_text("doomed\n", encoding="utf-8")
    ledger = root / "docs/development/ledger.md"
    ledger.write_text("## Step ledger\n", encoding="utf-8")
    _run(["git", "init", "-q"], root)
    _run(["git", "config", "user.email", "t@t"], root)
    _run(["git", "config", "user.name", "t"], root)
    _run(["git", "add", "-A"], root)
    _run(["git", "commit", "-qm", "init"], root)
    ledger.write_text(
        "## Step ledger\n- [x] Step 1: DONE - look-back: re-read the step\n",
        encoding="utf-8",
    )
    _run(["git", "add", "docs/development/ledger.md"], root)
    _run(["git", "rm", "-q", "docs/development/plans/doomed.md"], root)
    return root


def _broken_git_bin(bin_dir: Path, failing_subcommand: str) -> Path:
    """A `git` that works for everything EXCEPT one subcommand — the realistic partial
    tool failure a `command -v git` presence check cannot catch."""
    bin_dir.mkdir(parents=True, exist_ok=True)
    stub = bin_dir / "git"
    stub.write_text(
        "#!/bin/bash\n"
        f'for a in "$@"; do [ "$a" = "{failing_subcommand}" ] && exit 1; done\n'
        f'exec "{_REAL_GIT}" "$@"\n',
        encoding="utf-8",
    )
    stub.chmod(0o755)
    return bin_dir


def _only_bin(bin_dir: Path, tools: list[str]) -> Path:
    """A PATH holding ONLY the named tools — used to make jq or git disappear."""
    bin_dir.mkdir(parents=True, exist_ok=True)
    for tool in tools:
        if found := shutil.which(tool):
            (bin_dir / tool).symlink_to(found)
    return bin_dir


def _gate(
    repo: Path, *, path: str | None = None, command: str = "git commit -m x"
) -> int:
    payload = json.dumps({"tool_input": {"command": command}, "cwd": str(repo)})
    env = dict(os.environ)
    if path is not None:
        env["PATH"] = path
    return subprocess.run(
        ["bash", str(_GATE)], input=payload, text=True, capture_output=True, env=env
    ).returncode


def test_healthy_git_blocks_the_unswept_deletion(tmp_path: Path) -> None:
    """Baseline — without it the fail-closed legs below prove nothing."""
    assert _gate(_sandbox_repo(tmp_path / "repo")) == 2


@pytest.mark.parametrize("failing_subcommand", ["diff", "show"])
def test_a_partial_git_failure_blocks(tmp_path: Path, failing_subcommand: str) -> None:
    bin_dir = _broken_git_bin(
        tmp_path / f"bin-{failing_subcommand}", failing_subcommand
    )
    repo = _sandbox_repo(tmp_path / f"repo-{failing_subcommand}")
    assert _gate(repo, path=f"{bin_dir}:{os.environ['PATH']}") == 2


_BASE_TOOLS = [
    "bash",
    "grep",
    "sed",
    "awk",
    "basename",
    "dirname",
    "cat",
    "printf",
    "mktemp",
]


def test_missing_jq_blocks(tmp_path: Path) -> None:
    bin_dir = _only_bin(tmp_path / "nojq", [*_BASE_TOOLS, "git"])
    assert _gate(_sandbox_repo(tmp_path / "repo"), path=str(bin_dir)) == 2


def test_missing_git_blocks(tmp_path: Path) -> None:
    bin_dir = _only_bin(tmp_path / "nogit", [*_BASE_TOOLS, "jq"])
    assert _gate(_sandbox_repo(tmp_path / "repo"), path=str(bin_dir)) == 2


def test_failing_jq_blocks(tmp_path: Path) -> None:
    bin_dir = tmp_path / "brokenjq"
    bin_dir.mkdir()
    (bin_dir / "jq").write_text("#!/bin/bash\nexit 1\n", encoding="utf-8")
    (bin_dir / "jq").chmod(0o755)
    repo = _sandbox_repo(tmp_path / "repo")
    assert _gate(repo, path=f"{bin_dir}:{os.environ['PATH']}") == 2


def test_a_non_commit_still_passes_untouched(tmp_path: Path) -> None:
    """Fail-closed must not turn the gate into a brick."""
    assert _gate(_sandbox_repo(tmp_path / "repo"), command="ls -la") == 0
