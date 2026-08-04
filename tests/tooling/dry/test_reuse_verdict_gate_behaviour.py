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
_PLAN = f"{_PLANS}/2026-07-09-bar-plan.md"
# a doc parked in plans/ that is NOT a plan (a case bank, an accumulator, an archive):
# repair 368 narrowed the gate's GENRE to *-plan.md, so this one is never gated
_NON_PLAN = f"{_PLANS}/2026-07-09-case-bank.md"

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


# ── repair 368: genre · touch scope · birth date ───────────────────────────────


def test_non_plan_doc_in_plans_dir_is_not_gated(tmp_path: Path) -> None:
    """GENRE: only *-plan.md carries a Self-verify duty. A case bank / accumulator
    parked in plans/ has none — blocking it was a recorded false-fire."""
    repo = _make_repo(tmp_path)
    _stage(repo, _NON_PLAN, "# Case bank\n\nrows, no Self-verify block\n")
    assert _run_hook(repo) == 0


def test_dirty_plan_the_commit_does_not_touch_is_skipped(tmp_path: Path) -> None:
    """TOUCH SCOPE: a merely-dirty/untracked plan no longer hard-blocks a commit
    that stages an unrelated path (the recorded false-fire)."""
    repo = _make_repo(tmp_path)
    (repo / _PLAN).write_text("# Bar\nno self-verify\n")  # left untracked
    (repo / "other.md").write_text("unrelated\n")
    assert _run_hook(repo, command="git add other.md && git commit -m x") == 0


def test_dirty_plan_the_commit_does_stage_still_blocks(tmp_path: Path) -> None:
    """…and the guard still fires when the command WOULD stage that plan."""
    repo = _make_repo(tmp_path)
    (repo / _PLAN).write_text("# Bar\nno self-verify\n")  # left untracked
    assert _run_hook(repo, command=f"git add {_PLAN} && git commit -m x") == 2


def test_metadata_only_staged_plan_is_not_revalidated(tmp_path: Path) -> None:
    """TOUCH SCOPE: a staged entry with no body hunk (here a mode-only change)
    brings no new content to verify, so the gate is not re-opened on it."""
    repo = _make_repo(tmp_path)
    _stage(repo, _PLAN, _SELF_VERIFY_MINUS_REUSE)  # incomplete — would block if re-checked
    _git(repo, "commit", "-q", "-m", "seed plan")
    (repo / _PLAN).chmod(0o755)
    _git(repo, "add", _PLAN)
    assert _run_hook(repo) == 0


def _seed_plan_born(repo: Path, body: str, when: str) -> None:
    """Commit the plan with a fixed author/committer date = its birth date."""
    _stage(repo, _PLAN, body)
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-q", "-m", "seed", "--date", when],
        check=True,
        capture_output=True,
        env={"GIT_COMMITTER_DATE": when, "PATH": "/usr/bin:/bin", "HOME": str(repo)},
    )


def test_plan_born_before_a_gate_is_not_asked_for_it(tmp_path: Path) -> None:
    """BIRTH DATE: REUSE-CATALOG became required 2026-07-08; a plan first committed
    on 2026-07-01 is judged by the bar of its own day."""
    repo = _make_repo(tmp_path)
    _seed_plan_born(repo, _SELF_VERIFY_MINUS_REUSE, "2026-07-01T00:00:00Z")
    _stage(repo, _PLAN, _SELF_VERIFY_MINUS_REUSE + "- [x] extra edit line\n")
    assert _run_hook(repo) == 0


def test_plan_born_after_a_gate_is_still_asked_for_it(tmp_path: Path) -> None:
    """…the control: born after the epoch, the same missing gate still blocks."""
    repo = _make_repo(tmp_path)
    _seed_plan_born(repo, _SELF_VERIFY_MINUS_REUSE, "2026-07-20T00:00:00Z")
    _stage(repo, _PLAN, _SELF_VERIFY_MINUS_REUSE + "- [x] extra edit line\n")
    assert _run_hook(repo) == 2


def test_date_handling_is_portable() -> None:
    """No GNU-only `date -d` construct, and every EPOCH_* read is guarded against
    an empty value (an unknown epoch must fall to 0 = always required, not to a skip)."""
    text = _HOOK.read_text()
    assert "date -d" not in text and "date --date" not in text
    for line in text.splitlines():
        if "EPOCH_" in line and "printf" in line:
            assert ":-0}" in line, line


# ── repair 274: verdict PARAGRAPH scope · every BLOCKED message names its matcher ──


def test_line_wrapped_verdict_with_key_on_continuation_line_allows(tmp_path: Path) -> None:
    """R4 reads the whole verdict PARAGRAPH, not just the verdict LINE. A compliant
    verdict an editor wrapped — key on the continuation line — was blocked twice on
    correct plans; that is the recorded false-fire this repair closes."""
    repo = _make_repo(tmp_path)
    _stage(
        repo,
        _NEW_DESIGN,
        "# Foo\n"
        "Reuse verdict: extend the sender that already fans one message out to a topic,\n"
        "namely `libs.telegram.group_sender` (ladder rung 2 — same fan-out shape)\n"
        "\n## New components/concepts\n\n- probe report pasted\n",
    )
    assert _run_hook(repo) == 0


def test_catalog_key_in_a_separate_paragraph_still_blocks(tmp_path: Path) -> None:
    """…and the scope really does END at the blank line: a key parked in the NEXT
    paragraph is not the verdict naming a key, so the floor still holds."""
    repo = _make_repo(tmp_path)
    _stage(
        repo,
        _NEW_DESIGN,
        "# Foo\n"
        "Reuse verdict: extend the thing discussed below\n"
        "\n`libs.telegram.group_sender`\n"
        "\n## New components/concepts\n\n- r\n",
    )
    assert _run_hook(repo) == 2


def test_numbered_self_verify_heading_is_accepted(tmp_path: Path) -> None:
    """The heading matcher is numbering-tolerant (repair 183) — pinned here because the
    BLOCKED message now TELLS the author so; the claim must stay true."""
    repo = _make_repo(tmp_path)
    body = (_SELF_VERIFY_MINUS_REUSE + _REUSE_CATALOG_LINE).replace(
        "## Self-verify (gate — Plan)", "## 8. Self-verify (gate — Plan)"
    )
    _stage(repo, _PLAN, body)
    assert _run_hook(repo) == 0


def test_every_blocked_verdict_discloses_its_matcher_and_scope() -> None:
    """Each gate verdict ('BLOCKED —', em dash) must quote the matcher it used and the
    scope that matcher ran over, so a false-fire is debuggable from the message alone.
    The fail-closed tool-failure messages ('BLOCKED - ', hyphen) are exempt: no matcher
    ever ran in those."""
    lines = _HOOK.read_text().splitlines()
    verdicts = [i for i, ln in enumerate(lines) if "BLOCKED —" in ln]
    assert len(verdicts) >= 5, f"expected every gate verdict, found {len(verdicts)}"
    for i in verdicts:
        window = "\n".join(lines[i : i + 22])
        assert "MATCHER" in window, f"line {i + 1} verdict quotes no matcher:\n{window}"
        assert "SCOPE" in window, f"line {i + 1} verdict states no scope:\n{window}"


def test_self_verify_heading_message_explains_the_line_anchor() -> None:
    """The heading check is the one that cost two edit cycles: its message must say the
    heading STARTS the line, show forms that do NOT match, and settle the numbered form."""
    text = _HOOK.read_text()
    assert "^## *[0-9.]* *Self-verify" in text          # the matcher, quoted verbatim
    assert "START the line" in text
    for non_matching in ("### Self-verify", "**## Self-verify**", "## Task 8 — Self-verify"):
        assert non_matching in text, non_matching
    assert "## 8. Self-verify" in text and "accepted" in text


# ── the hook itself must stay syntactically valid ──────────────────────────────


def test_hook_syntax_is_valid() -> None:
    proc = subprocess.run(["bash", "-n", str(_HOOK)], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
