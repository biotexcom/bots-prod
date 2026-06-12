"""Lock setup_potential_normalizer.sh output (Phase: docs-system-foundation)."""

import shutil
import subprocess
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]


def _run_in_sandbox(tmp_path: Path) -> Path:
    shutil.copytree(_ROOT / "scripts", tmp_path / "scripts")
    shutil.copytree(_ROOT / "docs", tmp_path / "docs")
    result = subprocess.run(
        ["bash", str(tmp_path / "scripts" / "setup_potential_normalizer.sh")],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        f"script failed:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )
    return tmp_path / "potential-normalizer"


def test_claude_md_built_from_system_normalizer_source(tmp_path: Path) -> None:
    norm = _run_in_sandbox(tmp_path)
    built = (norm / "CLAUDE.md").read_text(encoding="utf-8")
    source = (
        tmp_path
        / "docs"
        / "potential"
        / "system"
        / "normalizer"
        / "potential-normalizer-claude.md"
    ).read_text(encoding="utf-8")
    assert built == source


def test_seven_rule_files_present(tmp_path: Path) -> None:
    # Smart-normalizer Part A: tracks died, actions + the three curator rule
    # files (reason-quality / pipeline-knowledge / treatment) shipped (design §7).
    norm = _run_in_sandbox(tmp_path)
    rules = {p.name for p in (norm / ".claude" / "rules").glob("*.md")}
    assert rules == {
        "potential-normalizer-formatting.md",
        "potential-normalizer-glossary.md",
        "potential-normalizer-examples.md",
        "potential-normalizer-actions.md",
        "reason-quality.md",
        "pipeline-knowledge.md",
        "treatment.md",
    }


def test_rerun_is_idempotent(tmp_path: Path) -> None:
    # Runs on every deploy build; a second run must reproduce the same output.
    norm = _run_in_sandbox(tmp_path)
    first_claude = (norm / "CLAUDE.md").read_text(encoding="utf-8")
    first_rules = {p.name for p in (norm / ".claude" / "rules").glob("*.md")}
    rerun = subprocess.run(
        ["bash", str(tmp_path / "scripts" / "setup_potential_normalizer.sh")],
        capture_output=True,
        text=True,
    )
    assert rerun.returncode == 0, (
        f"re-run failed:\nSTDOUT:\n{rerun.stdout}\nSTDERR:\n{rerun.stderr}"
    )
    assert (norm / "CLAUDE.md").read_text(encoding="utf-8") == first_claude
    assert {p.name for p in (norm / ".claude" / "rules").glob("*.md")} == first_rules
