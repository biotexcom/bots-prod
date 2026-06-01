"""Lock setup_qa_assistant.sh output (Phase: call-skills-rewrite).

Runs the REAL script inside a throwaway copy of scripts/ + docs/ so PROJECT_ROOT
resolves to tmp_path and nothing in the repo is touched. potential ships as
eager-loaded rules; call ships as Claude Code Skills (one SKILL.md per flat
manager spec) plus a generated specs-index. These are SYNC tests — the script is
a subprocess, no asyncio involved.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]  # tests/libs/scripts/ -> repo root

# The assistant is a READ-ONLY Q&A surface; this deny-list is its only sandbox.
# Dropping any entry (esp. Bash/Read) would silently let it execute or read.
_EXPECTED_DENY = {"Edit", "Write", "Bash", "NotebookEdit", "Read"}


def _copy_sandbox(tmp_path: Path) -> None:
    shutil.copytree(_ROOT / "scripts", tmp_path / "scripts")
    shutil.copytree(_ROOT / "docs", tmp_path / "docs")


def _run_script(tmp_path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(tmp_path / "scripts" / "setup_qa_assistant.sh")],
        capture_output=True,
        text=True,
    )


def _run_in_sandbox(tmp_path: Path) -> Path:
    _copy_sandbox(tmp_path)
    result = _run_script(tmp_path)
    assert result.returncode == 0, (
        f"script failed:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )
    return tmp_path / "qa-assistant"


def _flat_call_specs(tmp_path: Path) -> set[str]:
    return {p.stem for p in (tmp_path / "docs" / "call").glob("*.md")}


def _skill_dirs(qa: Path) -> set[str]:
    return {p.name for p in (qa / ".claude" / "skills").iterdir() if p.is_dir()}


def test_claude_md_built_from_assistant_prompt(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    built = (qa / "CLAUDE.md").read_text(encoding="utf-8")
    source = (tmp_path / "docs" / "qa" / "system" / "assistant-claude.md").read_text(
        encoding="utf-8"
    )
    assert built == source


def test_rules_equal_flat_potential_specs(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    rules = {p.name for p in (qa / ".claude" / "rules").glob("*.md")}
    flat = {p.name for p in (tmp_path / "docs" / "potential").glob("*.md")}
    assert rules == flat, f"rules != flat potential specs; diff={rules ^ flat}"


def test_call_flat_specs_become_skills_verbatim(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    for stem in _flat_call_specs(tmp_path):
        skill = qa / ".claude" / "skills" / f"call-{stem}" / "SKILL.md"
        assert skill.is_file(), f"missing skill for call-{stem}"
        flat = (tmp_path / "docs" / "call" / f"{stem}.md").read_text(encoding="utf-8")
        assert skill.read_text(encoding="utf-8") == flat, (
            f"call-{stem}/SKILL.md is not a verbatim copy of the flat spec"
        )


def test_skill_dirs_are_exactly_call_specs_plus_index(tmp_path: Path) -> None:
    # Set equality is the leak guard: any file from docs/**/system/** turned into
    # a skill, or any missing/extra skill, breaks this. specs-index is the only
    # non-spec skill.
    qa = _run_in_sandbox(tmp_path)
    expected = {f"call-{stem}" for stem in _flat_call_specs(tmp_path)} | {"specs-index"}
    assert _skill_dirs(qa) == expected, (
        f"skill dirs drifted: {_skill_dirs(qa) ^ expected}"
    )


def test_no_system_file_leaks_into_skills(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    skills = _skill_dirs(qa)
    # A system/-only basename must never become a skill folder.
    system_only_stems = {
        p.stem
        for p in (tmp_path / "docs").glob("**/system/**/*.md")
        if p.stem not in _flat_call_specs(tmp_path)
    }
    leaked = {s for s in skills if s.removeprefix("call-") in system_only_stems}
    assert not leaked, f"system/-only files leaked into skills: {leaked}"
    # Belt-and-braces: known engine-only / deleted names must not appear.
    for forbidden in ("call-db-schema", "call-batch-distribution", "call-call-log"):
        assert forbidden not in skills


def test_each_skill_is_single_self_contained_file(tmp_path: Path) -> None:
    # ≤500-line, no-bundled-sub-files rule: the read-only assistant cannot Read,
    # so a skill must be exactly one SKILL.md with no sibling files.
    qa = _run_in_sandbox(tmp_path)
    for d in (qa / ".claude" / "skills").iterdir():
        if not d.is_dir():
            continue
        files = sorted(p.name for p in d.iterdir())
        assert files == ["SKILL.md"], f"{d.name} is not a single SKILL.md: {files}"


def test_specs_index_lists_every_call_skill(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    index = qa / ".claude" / "skills" / "specs-index" / "SKILL.md"
    assert index.is_file(), "specs-index skill missing"
    body = index.read_text(encoding="utf-8")
    assert body.startswith("---\nname: specs-index\n"), "specs-index needs frontmatter"
    for stem in _flat_call_specs(tmp_path):
        # Require a full entry line WITH a non-empty title — a substring check
        # would pass on a titleless "- **call-x** — " (broken H1 extraction),
        # which is a real navigation regression for the read-only assistant.
        assert re.search(rf"(?m)^- \*\*call-{re.escape(stem)}\*\* — \S", body), (
            f"specs-index has no titled entry for call-{stem}"
        )


def test_no_system_file_leaks_into_rules(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    rules = {p.name for p in (qa / ".claude" / "rules").glob("*.md")}
    system_names = {p.name for p in (tmp_path / "docs").glob("**/system/**/*.md")}
    flat_potential = {p.name for p in (tmp_path / "docs" / "potential").glob("*.md")}
    system_only = system_names - flat_potential
    leaked = rules & system_only
    assert not leaked, f"system/-only files leaked into assistant rules: {leaked}"
    for forbidden in ("db-schema.md", "logging-events.md", "qa-claude.md"):
        assert forbidden not in rules
    assert not any(n.startswith("potential-normalizer-") for n in rules)


def test_no_rule_content_matches_a_system_file(tmp_path: Path) -> None:
    # The name-based leak guards above are blind to colliding basenames: a flat
    # potential/transfer.md and a potential/system/transfer.md share a name, so
    # `system_only = system - flat` exempts it and a recursive rules glob could
    # ship system content under a flat name undetected. Lock by CONTENT instead —
    # no copied rule may be byte-identical to any docs/**/system/** file.
    qa = _run_in_sandbox(tmp_path)
    system_files = (tmp_path / "docs").glob("**/system/**/*.md")
    system_bytes = {p.read_bytes() for p in system_files}
    for rule in (qa / ".claude" / "rules").glob("*.md"):
        assert rule.read_bytes() not in system_bytes, (
            f"a system/ file leaked into assistant rules as {rule.name}"
        )


def test_script_fails_when_no_call_specs(tmp_path: Path) -> None:
    # Locks the fail-loud guard: a checkout that lost docs/call/*.md must abort
    # (exit != 0), not silently ship an assistant with an empty specs-index.
    _copy_sandbox(tmp_path)
    shutil.rmtree(tmp_path / "docs" / "call")
    result = _run_script(tmp_path)
    assert result.returncode != 0, "script must fail when no call specs exist"
    assert "no manager specs" in result.stderr.lower(), result.stderr


def test_settings_deny_list_locks_assistant_read_only(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    raw = (qa / ".claude" / "settings.json").read_text(encoding="utf-8")
    settings = json.loads(raw)
    assert set(settings["permissions"]["deny"]) == _EXPECTED_DENY, (
        f"assistant sandbox deny-list drifted: {settings['permissions']['deny']}"
    )


def test_settings_allows_only_the_skill_tool(tmp_path: Path) -> None:
    # Skills are useless if the assistant cannot invoke them; an over-broad allow
    # would breach the read-only sandbox. Lock the allow-list to exactly Skill.
    qa = _run_in_sandbox(tmp_path)
    raw = (qa / ".claude" / "settings.json").read_text(encoding="utf-8")
    settings = json.loads(raw)
    assert settings["permissions"]["allow"] == ["Skill"], (
        f"assistant allow-list drifted: {settings['permissions'].get('allow')}"
    )


def test_rerun_is_idempotent(tmp_path: Path) -> None:
    # The script runs on EVERY deploy build; a second run must reproduce the same
    # CLAUDE.md + rules + skills, not fail (git-init guard) or accumulate cruft.
    qa = _run_in_sandbox(tmp_path)
    first_claude = (qa / "CLAUDE.md").read_text(encoding="utf-8")
    first_rules = {p.name for p in (qa / ".claude" / "rules").glob("*.md")}
    first_skills = _skill_dirs(qa)
    first_index = (qa / ".claude" / "skills" / "specs-index" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    rerun = _run_script(tmp_path)
    assert rerun.returncode == 0, (
        f"re-run failed:\nSTDOUT:\n{rerun.stdout}\nSTDERR:\n{rerun.stderr}"
    )
    assert (qa / "CLAUDE.md").read_text(encoding="utf-8") == first_claude
    assert {p.name for p in (qa / ".claude" / "rules").glob("*.md")} == first_rules
    assert _skill_dirs(qa) == first_skills
    assert (qa / ".claude" / "skills" / "specs-index" / "SKILL.md").read_text(
        encoding="utf-8"
    ) == first_index
