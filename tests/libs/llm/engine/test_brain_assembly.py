from __future__ import annotations

from pathlib import Path

import pytest

from libs.llm.engine.claude_process_manager import ClaudeProcessManager, _read_brain


def _make_brain(root: Path) -> str:
    (root / ".claude" / "rules").mkdir(parents=True)
    (root / "CLAUDE.md").write_text("ROLE", encoding="utf-8")
    (root / ".claude" / "rules" / "2-b.md").write_text("BBB", encoding="utf-8")
    (root / ".claude" / "rules" / "1-a.md").write_text("AAA", encoding="utf-8")
    return str(root)


def test_read_brain_orders_claude_then_sorted_rules_then_common(tmp_path: Path) -> None:
    brain = _make_brain(tmp_path / "surface")
    common = tmp_path / "common.md"
    common.write_text("COMMON", encoding="utf-8")
    assembled = _read_brain(brain, (str(common),))
    assert assembled == "ROLE\n\nAAA\n\nBBB\n\nCOMMON"


def test_read_brain_missing_claude_raises(tmp_path: Path) -> None:
    (tmp_path / ".claude" / "rules").mkdir(parents=True)
    with pytest.raises(FileNotFoundError):
        _read_brain(str(tmp_path), ())


def test_read_brain_without_rules_dir_is_claude_plus_common(tmp_path: Path) -> None:
    (tmp_path / "CLAUDE.md").write_text("ONLY", encoding="utf-8")
    assert _read_brain(str(tmp_path), ()) == "ONLY"


def test_manager_with_brain_dir_reads_prompt_at_construction(tmp_path: Path) -> None:
    (tmp_path / "CLAUDE.md").write_text("ROLE", encoding="utf-8")
    mgr = ClaudeProcessManager(cwd=str(tmp_path), brain_dir=str(tmp_path))
    assert mgr._system_prompt == "ROLE"


def test_manager_without_brain_dir_has_no_system_prompt(tmp_path: Path) -> None:
    mgr = ClaudeProcessManager(cwd="/x")
    assert mgr._system_prompt is None
