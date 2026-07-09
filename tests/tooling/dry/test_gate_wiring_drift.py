"""Gate-wiring locks: the dry-2 §4.8 texts + the hook keyword stay wired (dry-2)."""

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]


def _read(rel: str) -> str:
    return (_ROOT / rel).read_text()


def test_dev_design_has_reuse_gate() -> None:
    text = _read(".claude/skills/dev-design/SKILL.md")
    assert "Reuse gate" in text
    assert "docs/system/dry-registry.md" in text


def test_dev_plan_has_catalog_check_and_gate() -> None:
    text = _read(".claude/skills/dev-plan/SKILL.md")
    assert "Catalog check (MANDATORY)" in text
    assert text.count("REUSE-CATALOG") >= 3  # §3 bullet + §6 item + block template
    assert "SEVEN named" not in text  # stale count would desync skill vs hook
    assert "all seven" not in text


def test_hook_requires_reuse_catalog_gate() -> None:
    hook = _read(".claude/hooks/require-selfverify.sh")
    gates_line = next(
        line for line in hook.splitlines() if line.startswith("REQUIRED_GATES=")
    )
    assert "REUSE-CATALOG" in gates_line


def test_dev_execute_has_dry_in_flow() -> None:
    text = _read(".claude/skills/dev-execute/SKILL.md")
    assert "NEVER write the 3rd duplicate" in text
