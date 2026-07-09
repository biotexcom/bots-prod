"""Harness drift-locks for the ast-grep half (dry-1 T2, design §4.2)."""

from pathlib import Path

import yaml  # PyYAML 6.0.3 — present transitively (proven at Plan)

_ROOT = Path(__file__).resolve().parents[3]
_AG = _ROOT / "tooling/dry/ast-grep"


def _rules() -> list[dict[str, object]]:
    return [
        yaml.safe_load((_AG / "rules" / p.name).read_text())
        for p in sorted((_AG / "rules").glob("*.yml"))
    ]


def test_canary_fixture_is_tracked_and_matchable() -> None:
    fixture = _AG / "canary" / "canary_fixture.py"
    assert "dry_canary_marker(" in fixture.read_text()


def test_every_rule_is_error_severity_except_canary() -> None:
    for rule in _rules():
        if rule["id"] == "dry-canary":
            assert rule["severity"] == "warning"
            assert rule["files"] == ["canary/**"]  # projectDir-relative — plan C13
        else:
            assert rule["severity"] == "error", rule["id"]


def test_every_rule_has_a_rule_test_file() -> None:
    for rule in _rules():
        assert (_AG / "rule-tests" / f"{rule['id']}-test.yml").exists(), rule["id"]
