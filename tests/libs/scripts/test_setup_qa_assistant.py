"""Lock setup_qa_assistant.sh output (Phase: potential-skills).

Runs the REAL script inside a throwaway copy of scripts/ + docs/ so PROJECT_ROOT
resolves to tmp_path and nothing in the repo is touched. Every _SKILL_PROJECTS
project (call, potential, qa, webapp, ad_telegram) ships as Claude Code Skills
(one SKILL.md per flat manager spec, folder-prefixed <proj>-<stem>) plus a
generated per-project-section specs-index. There is no eager
.claude/rules/ copy any more. These are SYNC tests — the script is a subprocess,
no asyncio involved.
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

# Projects whose flat manager specs ship as Skills (mirror of the script's
# SKILL_PROJECTS). Adding a project here + in the script is the only edit needed.
_SKILL_PROJECTS = ("call", "potential", "qa", "webapp", "ad_telegram", "lab")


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


def _flat_specs(tmp_path: Path, proj: str) -> set[str]:
    return {p.stem for p in (tmp_path / "docs" / proj).glob("*.md")}


def _all_skill_stems(tmp_path: Path) -> set[str]:
    return {
        f"{proj}-{stem}"
        for proj in _SKILL_PROJECTS
        for stem in _flat_specs(tmp_path, proj)
    }


def _skill_dirs(qa: Path) -> set[str]:
    return {p.name for p in (qa / ".claude" / "skills").iterdir() if p.is_dir()}


def test_claude_md_built_from_assistant_prompt(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    built = (qa / "CLAUDE.md").read_text(encoding="utf-8")
    source = (tmp_path / "docs" / "qa" / "system" / "assistant-claude.md").read_text(
        encoding="utf-8"
    )
    assert built == source


def test_flat_specs_become_skills_verbatim(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    for proj in _SKILL_PROJECTS:
        for stem in _flat_specs(tmp_path, proj):
            skill = qa / ".claude" / "skills" / f"{proj}-{stem}" / "SKILL.md"
            assert skill.is_file(), f"missing skill for {proj}-{stem}"
            flat = (tmp_path / "docs" / proj / f"{stem}.md").read_text(encoding="utf-8")
            assert skill.read_text(encoding="utf-8") == flat, (
                f"{proj}-{stem}/SKILL.md is not a verbatim copy of the flat spec"
            )


def test_skill_dirs_are_exactly_specs_plus_index(tmp_path: Path) -> None:
    # Set equality is the leak guard: any file from docs/**/system/** turned into
    # a skill, or any missing/extra skill, breaks this. specs-index is the only
    # non-spec skill.
    qa = _run_in_sandbox(tmp_path)
    expected = _all_skill_stems(tmp_path) | {"specs-index"}
    assert _skill_dirs(qa) == expected, (
        f"skill dirs drifted: {_skill_dirs(qa) ^ expected}"
    )


def test_no_system_file_leaks_into_skills(tmp_path: Path) -> None:
    # Catches system/-ONLY stems shipped as skills. A system file SHARING a stem
    # with a flat spec (list, track-b, …) is excluded from `system_only`, so a
    # wrong-source copy of THOSE is caught instead by the byte-equality check in
    # test_flat_specs_become_skills_verbatim, not here.
    qa = _run_in_sandbox(tmp_path)
    skills = _skill_dirs(qa)
    flat_stems = {
        stem for proj in _SKILL_PROJECTS for stem in _flat_specs(tmp_path, proj)
    }
    system_only = {
        p.stem
        for p in (tmp_path / "docs").glob("**/system/**/*.md")
        if p.stem not in flat_stems
    }
    leaked = {
        s
        for s in skills
        for proj in _SKILL_PROJECTS
        if s.startswith(f"{proj}-") and s[len(proj) + 1 :] in system_only
    }
    assert not leaked, f"system/-only files leaked into skills: {leaked}"
    for forbidden in (
        "call-db-schema",
        "potential-db-schema",
        "potential-redis-keys",
        "potential-card-modes",
        "potential-events-catalog",
        "potential-pipeline-overview",
    ):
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


def test_specs_index_has_both_sections_and_lists_every_skill(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    index = qa / ".claude" / "skills" / "specs-index" / "SKILL.md"
    assert index.is_file(), "specs-index skill missing"
    body = index.read_text(encoding="utf-8")
    assert body.startswith("---\nname: specs-index\n"), "specs-index needs frontmatter"
    # The brain + specs-index are English (assistant-internal; the manager never
    # reads them — the assistant answers in the manager's language at runtime).
    assert "## Calling" in body, "specs-index missing the Calling section"
    assert "## Potential" in body, "specs-index missing the Potential section"
    assert "## Assistant (❓)" in body, "specs-index missing the Assistant section"
    assert "## Form (anketa)" in body, "specs-index missing the Form section"
    assert "## Ads (leads)" in body, "specs-index missing the Ads section"
    for proj in _SKILL_PROJECTS:
        for stem in _flat_specs(tmp_path, proj):
            # Require a full entry line WITH a non-empty title — a substring check
            # would pass on a titleless "- **proj-x** — " (broken H1 extraction),
            # a real navigation regression for the read-only assistant.
            assert re.search(
                rf"(?m)^- \*\*{re.escape(proj)}-{re.escape(stem)}\*\* — \S", body
            ), f"specs-index has no titled entry for {proj}-{stem}"


def test_no_rules_dir_created(tmp_path: Path) -> None:
    # Potential no longer eager-loads via .claude/rules/ — it ships as Skills.
    # A STALE rules/ dir left by a previous (pre-migration) build must be wiped,
    # else the assistant would double-load (eager rules + skills). Pre-seed one.
    _copy_sandbox(tmp_path)
    stale = tmp_path / "qa-assistant" / ".claude" / "rules"
    stale.mkdir(parents=True)
    (stale / "list.md").write_text("legacy eager rule", encoding="utf-8")
    result = _run_script(tmp_path)
    assert result.returncode == 0, (
        f"script failed:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )
    assert not stale.exists(), "stale legacy rules/ dir must be removed on re-run"


def test_script_fails_when_no_call_specs(tmp_path: Path) -> None:
    # Locks the fail-loud guard: a checkout that lost docs/<proj>/*.md must abort
    # (exit != 0), not silently ship an assistant with an empty specs-index.
    # docs/qa/system/ must SURVIVE (the script copies assistant-claude.md from
    # there), so for qa only the flat specs are removed — otherwise the script
    # would fail on the cp instead of the zero-skills guard under test.
    _copy_sandbox(tmp_path)
    shutil.rmtree(tmp_path / "docs" / "call")
    shutil.rmtree(tmp_path / "docs" / "potential")
    shutil.rmtree(tmp_path / "docs" / "webapp")
    shutil.rmtree(tmp_path / "docs" / "ad_telegram")
    for flat in (tmp_path / "docs" / "qa").glob("*.md"):
        flat.unlink()
    result = _run_script(tmp_path)
    assert result.returncode != 0, "script must fail when no manager specs exist"
    # The §11.6 per-project guard fires first with a precise message naming the
    # project whose specs vanished (here `call`, first in SKILL_PROJECTS).
    assert "produced 0 skills" in result.stderr.lower(), result.stderr


def test_settings_deny_list_locks_assistant_read_only(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    raw = (qa / ".claude" / "settings.json").read_text(encoding="utf-8")
    settings = json.loads(raw)
    assert set(settings["permissions"]["deny"]) == _EXPECTED_DENY, (
        f"assistant sandbox deny-list drifted: {settings['permissions']['deny']}"
    )


def test_settings_allows_only_skill_and_report_tool(tmp_path: Path) -> None:
    # Skills are useless if the assistant cannot invoke them; an over-broad allow
    # would breach the read-only sandbox. Lock the allow-list to exactly the Skill
    # tool + the role-gated Потенциальные report MCP tool (MCP1) — nothing else.
    qa = _run_in_sandbox(tmp_path)
    raw = (qa / ".claude" / "settings.json").read_text(encoding="utf-8")
    settings = json.loads(raw)
    assert settings["permissions"]["allow"] == [
        "Skill",
        "mcp__assistant__report_potential",
    ], f"assistant allow-list drifted: {settings['permissions'].get('allow')}"


def test_rerun_is_idempotent(tmp_path: Path) -> None:
    # The script runs on EVERY deploy build; a second run must reproduce the same
    # CLAUDE.md + skills + specs-index, not fail (git-init guard) or accumulate cruft.
    qa = _run_in_sandbox(tmp_path)
    first_claude = (qa / "CLAUDE.md").read_text(encoding="utf-8")
    first_skills = _skill_dirs(qa)
    first_index = (qa / ".claude" / "skills" / "specs-index" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    rerun = _run_script(tmp_path)
    assert rerun.returncode == 0, (
        f"re-run failed:\nSTDOUT:\n{rerun.stdout}\nSTDERR:\n{rerun.stderr}"
    )
    assert (qa / "CLAUDE.md").read_text(encoding="utf-8") == first_claude
    assert _skill_dirs(qa) == first_skills
    assert (qa / ".claude" / "skills" / "specs-index" / "SKILL.md").read_text(
        encoding="utf-8"
    ) == first_index
