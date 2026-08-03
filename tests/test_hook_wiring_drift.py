"""Drift-lock: the hook park stays wired (harden-skill hooks.md §Placement & speed
laws).

Two invariants, both proven by today's manual sweep and locked here:
- every registration in `.claude/settings.json` resolves to an EXISTING, EXECUTABLE
  file;
- every file in `.claude/hooks/` is WIRED — registered in settings, or called by another
  hook / a skill (the thin-wrapper pattern: dev-ledger-gate.sh delegates to
  commit-ledger-gate.sh). An unwired hook is dead code — the orphan law, hooks edition.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

from tests.boundary_helpers import iter_repo_files

_REPO_ROOT = Path(__file__).resolve().parent.parent
_HOOK_REF = re.compile(r"\.claude/hooks/([\w.-]+\.sh)")


def _registered_hook_names() -> set[str]:
    settings_path = _REPO_ROOT / ".claude/settings.json"
    settings = json.loads(settings_path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for matchers in settings.get("hooks", {}).values():
        for matcher in matchers:
            for hook in matcher.get("hooks", []):
                names.update(_HOOK_REF.findall(hook.get("command", "")))
    return names


def test_every_registration_resolves_to_an_executable_file() -> None:
    broken = [
        name
        for name in sorted(_registered_hook_names())
        if not (path := _REPO_ROOT / ".claude/hooks" / name).is_file()
        or not os.access(path, os.X_OK)
    ]
    assert broken == [], (
        "settings.json registers a hook that is missing or not executable:\n"
        + "\n".join(broken)
    )


def test_every_hook_file_is_wired() -> None:
    registered = _registered_hook_names()
    hook_files = list(iter_repo_files(suffix=".sh", under=".claude/hooks"))
    corpus_files = [
        p
        for p in iter_repo_files(under=".claude")
        if p.suffix in {".sh", ".md", ".json"}
    ]
    orphans: list[str] = []
    for hook in hook_files:
        if hook.name in registered:
            continue
        called_by_other = any(
            hook.name in p.read_text(encoding="utf-8", errors="ignore")
            for p in corpus_files
            if p != hook
        )
        if not called_by_other:
            orphans.append(hook.name)
    assert orphans == [], (
        "hook file with no wiring (not in settings, not called by any hook/skill) — "
        "wire it or retire it with a citation sweep:\n" + "\n".join(orphans)
    )


def _run_gate(
    tmp_path: Path, marker_body: str | None, target: str
) -> subprocess.CompletedProcess[str]:
    """Run the write gate inside a THROWAWAY git repo.

    Deliberately never touches the real `others/harden/marker.md`: the suite runs
    parallel workers, and swapping one shared file under them is a race that
    destroys a live marker (learned the hard way while writing this test). The
    hook only needs a git root and a path string, so a temp repo is a complete
    stand-in.
    """
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    if marker_body is not None:
        marker = tmp_path / "others/harden/marker.md"
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(marker_body, encoding="utf-8")
    return subprocess.run(
        ["bash", str(_REPO_ROOT / ".claude/hooks/require-harden-marker.sh")],
        input=json.dumps(
            {
                "tool_input": {"file_path": str(tmp_path / target)},
                "cwd": str(tmp_path),
            }
        ),
        capture_output=True,
        text=True,
        check=False,
    )


_COMPLETE = "target: t\ndate: d\ndocs-fetch: u\nform: prose — judgment call\n"
_NO_FORM = "target: t\ndate: d\ndocs-fetch: u\n"
_SKILL = ".claude/skills/dev-plan/SKILL.md"


def test_an_incomplete_marker_blocks_and_names_the_skill_that_decides_the_form(
    tmp_path: Path,
) -> None:
    """The repair that closes the real hole (2026-08-03, verifier verdict PARTIAL).

    Gating on the marker's PRESENCE leaves the routing rule unread in every
    legitimate repair: harden §0 writes the marker BEFORE the first edit, so a
    session that never opens SKILL.md never meets the rule — which is exactly how
    it was broken live. Gating on the marker's COMPLETENESS fires on the first
    edit of EVERY repair, including one already inside the pipeline.

    Asserts on the gate's STDERR, never on its source: an earlier version of this
    lock grepped the file and survived a mutant that deleted the message and left
    a comment behind.
    """
    run = _run_gate(tmp_path, _NO_FORM, _SKILL)

    assert run.returncode == 2, (
        "a marker with no form: line no longer blocks — the hole the verifier "
        "found is open again"
    )
    assert "superpowers:writing-skills" in run.stderr, (
        f"the message does not name the skill that decides the form:\n{run.stderr}"
    )
    assert "form:" in run.stderr, (
        f"the message does not say what to add to the marker:\n{run.stderr}"
    )


def test_a_complete_marker_lets_the_edit_through(tmp_path: Path) -> None:
    """The gate must not become a wall: a repair that declared its form proceeds."""
    assert _run_gate(tmp_path, _COMPLETE, _SKILL).returncode == 0


def test_no_marker_still_blocks_and_still_routes_to_the_skill(tmp_path: Path) -> None:
    """The original path keeps working, and it too names writing-skills — a
    session outside the pipeline needs the same instruction."""
    run = _run_gate(tmp_path, None, _SKILL)

    assert run.returncode == 2
    assert "superpowers:writing-skills" in run.stderr
    assert "FIRST" in run.stderr


def test_the_gate_still_ignores_what_it_never_governed(tmp_path: Path) -> None:
    """Completeness must not widen the gate's REACH. Production code, the
    owner-granted dry catalogue and the prod brains stay untouched."""
    for path in ("apps/main.py", ".claude/skills/dry/cards-lab.md",
                 "ai/surfaces/lab-operator/CLAUDE.md"):
        run = _run_gate(tmp_path / path.replace('/', '_'), _NO_FORM, path)
        assert run.returncode == 0, f"{path} became gated"
