"""Behavioural locks for the dev-cycle commit gates in ``require-selfverify.sh``.

The string-grep drift-locks in ``test_gate_wiring_drift.py`` assert the gate TEXT is
present; these assert the gate BEHAVIOUR — pipe a fake ``PreToolUse(Bash)`` payload
through the real hook inside a throwaway git repo and check the exit code. A gate that
is inverted, deleted, or whose ``--diff-filter=A`` exemption is broken flips an exit
code here even when every substring stays green — closing the silent-GREEN gate-hole
class dry-1 was burned by twice (jscpd baseline-wipe, ``check.sh`` size ``--check``).

exit 2 = BLOCKED, exit 0 = ALLOWED (the hook's own contract).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
_HOOK = _ROOT / ".claude" / "hooks" / "require-selfverify.sh"

_PLANS = "docs/development/plans"
_NEW_DESIGN = f"{_PLANS}/2026-07-09-foo-design.md"
_OLD_DESIGN = f"{_PLANS}/2026-07-01-old-design.md"
_PLAN = f"{_PLANS}/2026-07-09-bar.md"

_SELF_VERIFY_MINUS_REUSE = """\
# Bar plan
## Self-verify (gate — Plan)
- [x] OBSERVABILITY: PASS
- [x] ERROR-SURFACING: PASS
- [x] GROUND-TRUTH: PASS
- [x] CROSS-REFS: PASS
- [x] RED-FIXTURES: PASS
- [x] PATH-PIN: PASS
- [x] BLAST-GREP: PASS
"""
_REUSE_CATALOG_LINE = "- [x] REUSE-CATALOG: PASS — nearest X, Y; reused X\n"
_DESIGN_WITH_VERDICT = (
    "# Foo\n"
    "Reuse verdict: build new (no catalog neighbour — nothing shaped like this)\n"
    "\n## New components/concepts\n\n- probe report: nothing found\n"
)


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    (repo / _PLANS).mkdir(parents=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@t")
    _git(repo, "config", "user.name", "t")
    return repo


def _run_hook(repo: Path, command: str = "git commit -m x") -> int:
    """Invoke the real hook with a fake PreToolUse payload; return its exit code."""
    payload = json.dumps({"cwd": str(repo), "tool_input": {"command": command}})
    proc = subprocess.run(
        ["bash", str(_HOOK)], input=payload, text=True, capture_output=True
    )
    return proc.returncode


def _stage(repo: Path, rel: str, body: str) -> None:
    (repo / rel).write_text(body)
    _git(repo, "add", rel)


# ── reuse-verdict design gate ──────────────────────────────────────────────────


def test_new_design_without_verdict_blocks(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    _stage(repo, _NEW_DESIGN, "# Foo\nno verdict\n")
    assert _run_hook(repo) == 2


def test_new_design_with_verdict_allows(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    _stage(repo, _NEW_DESIGN, _DESIGN_WITH_VERDICT)
    assert _run_hook(repo) == 0


def test_modified_old_design_is_exempt(tmp_path: Path) -> None:
    """A MODIFIED (not newly-added) design is exempt via --diff-filter=A, even
    without a verdict line — proves the exemption, not just keyword presence."""
    repo = _make_repo(tmp_path)
    _stage(repo, _OLD_DESIGN, "# Old\nno verdict here\n")
    _git(repo, "commit", "-q", "-m", "seed old design")  # raw git — hook not installed
    _stage(repo, _OLD_DESIGN, "# Old\nno verdict here\nan extra edited line\n")
    assert _run_hook(repo) == 0


def test_combined_add_commit_untracked_design_blocks(tmp_path: Path) -> None:
    """Untracked design + combined `git add && git commit` → bypass guard blocks,
    because staging happens after the hook reads --cached."""
    repo = _make_repo(tmp_path)
    (repo / _NEW_DESIGN).write_text("# Bar\nno verdict\n")  # left untracked
    assert _run_hook(repo, command="git add -A && git commit -m x") == 2


def test_new_design_verdict_without_key_blocks(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    _stage(
        repo,
        _NEW_DESIGN,
        "# Foo\nReuse verdict: build new (ladder rung — none fit)\n"
        "\n## New components/concepts\n\n- report\n",
    )
    assert _run_hook(repo) == 2  # R4 floor: no backticked key, no honest hatch


def test_new_design_backticked_key_and_section_allows(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    _stage(
        repo,
        _NEW_DESIGN,
        "# Foo\nReuse verdict: extend `libs.telegram.group_sender`\n"
        "\n## New components/concepts\n\n- probe report pasted\n",
    )
    assert _run_hook(repo) == 0


def test_new_design_keyed_verdict_without_section_blocks(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    _stage(repo, _NEW_DESIGN, "# Foo\nReuse verdict: extend `libs.x`\n")
    assert _run_hook(repo) == 2  # R2 gate: section missing


def test_verdict_only_inside_indented_code_line_blocks(tmp_path: Path) -> None:
    # the 2026-07-04 string-literal rake — regression fixture (design §4.6 ①)
    repo = _make_repo(tmp_path)
    _stage(
        repo,
        _NEW_DESIGN,
        "# Foo\n    Reuse verdict: extend `libs.x`\n"
        "\n## New components/concepts\n\n- r\n",
    )
    assert _run_hook(repo) == 2


def test_wrong_heading_level_section_blocks(tmp_path: Path) -> None:
    # grill #9 — '### New components/concepts' must NOT satisfy the awk gate
    repo = _make_repo(tmp_path)
    _stage(
        repo,
        _NEW_DESIGN,
        "# Foo\nReuse verdict: extend `libs.x`\n\n### New components/concepts\n\n- r\n",
    )
    assert _run_hook(repo) == 2


# ── REUSE-CATALOG plan gate ────────────────────────────────────────────────────


def test_plan_without_reuse_catalog_blocks(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    _stage(repo, _PLAN, _SELF_VERIFY_MINUS_REUSE)
    assert _run_hook(repo) == 2


def test_plan_with_reuse_catalog_allows(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    _stage(repo, _PLAN, _SELF_VERIFY_MINUS_REUSE + _REUSE_CATALOG_LINE)
    assert _run_hook(repo) == 0


# ── the hook itself must stay syntactically valid ──────────────────────────────


def test_hook_syntax_is_valid() -> None:
    proc = subprocess.run(["bash", "-n", str(_HOOK)], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
