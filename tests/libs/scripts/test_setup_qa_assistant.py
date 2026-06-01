"""Lock setup_qa_assistant.sh output (Phase: docs-system-foundation).

Runs the REAL script inside a throwaway copy of scripts/ + docs/ so PROJECT_ROOT
resolves to tmp_path and nothing in the repo is touched.
"""

import json
import shutil
import subprocess
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]  # tests/libs/scripts/ -> repo root

# The assistant is a READ-ONLY Q&A surface; this deny-list is its only sandbox.
# Dropping any entry (esp. Bash/Read) would silently let it execute or read.
_EXPECTED_DENY = {"Edit", "Write", "Bash", "NotebookEdit", "Read"}


def _run_in_sandbox(tmp_path: Path) -> Path:
    shutil.copytree(_ROOT / "scripts", tmp_path / "scripts")
    shutil.copytree(_ROOT / "docs", tmp_path / "docs")
    result = subprocess.run(
        ["bash", str(tmp_path / "scripts" / "setup_qa_assistant.sh")],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        f"script failed:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )
    return tmp_path / "qa-assistant"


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


def test_no_system_file_leaks_into_rules(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    rules = {p.name for p in (qa / ".claude" / "rules").glob("*.md")}
    system_names = {p.name for p in (tmp_path / "docs").glob("**/system/**/*.md")}
    # Dual-spec pairs (the documentation law) legitimately share a basename
    # between the flat manager spec and its system/ twin — and the assistant
    # SHOULD receive the manager twin. A name only LEAKS if it lives under
    # system/ with NO flat manager counterpart (e.g. db-schema, logging-events,
    # the normalizer prompt): those must never reach the assistant's rules.
    # Subtract flat_potential specifically (not a union of every project's flat
    # specs) because the assistant's rules are copied ONLY from
    # docs/potential/*.md (see setup_qa_assistant.sh) — a manager twin living in
    # another project's flat dir is irrelevant to this leak surface.
    flat_potential = {p.name for p in (tmp_path / "docs" / "potential").glob("*.md")}
    system_only = system_names - flat_potential
    leaked = rules & system_only
    assert not leaked, f"system/-only files leaked into assistant rules: {leaked}"
    # Explicit belt-and-braces: the known relocated files must not appear.
    for forbidden in ("db-schema.md", "logging-events.md", "qa-claude.md"):
        assert forbidden not in rules
    assert not any(n.startswith("potential-normalizer-") for n in rules)


def test_settings_deny_list_locks_assistant_read_only(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    raw = (qa / ".claude" / "settings.json").read_text(encoding="utf-8")
    settings = json.loads(raw)
    deny = set(settings["permissions"]["deny"])
    assert deny == _EXPECTED_DENY, f"assistant sandbox deny-list drifted: {deny}"


def test_rerun_is_idempotent(tmp_path: Path) -> None:
    # The script runs on EVERY deploy build; a second run must reproduce the
    # same CLAUDE.md + rule set, not fail (git-init guard) or accumulate cruft.
    qa = _run_in_sandbox(tmp_path)
    first_claude = (qa / "CLAUDE.md").read_text(encoding="utf-8")
    first_rules = {p.name for p in (qa / ".claude" / "rules").glob("*.md")}
    rerun = subprocess.run(
        ["bash", str(tmp_path / "scripts" / "setup_qa_assistant.sh")],
        capture_output=True,
        text=True,
    )
    assert rerun.returncode == 0, (
        f"re-run failed:\nSTDOUT:\n{rerun.stdout}\nSTDERR:\n{rerun.stderr}"
    )
    assert (qa / "CLAUDE.md").read_text(encoding="utf-8") == first_claude
    assert {p.name for p in (qa / ".claude" / "rules").glob("*.md")} == first_rules
