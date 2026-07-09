"""Gate-wiring locks: the dry-2 §4.8 texts + the hook keyword stay wired (dry-2)."""

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]


def _read(rel: str) -> str:
    return (_ROOT / rel).read_text()


def test_dev_design_has_reuse_gate() -> None:
    text = _read(".claude/skills/dev-design/SKILL.md")
    assert "Reuse gate" in text
    assert "docs/system/dry-registry.md" in text
