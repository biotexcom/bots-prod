"""Harness drift-locks for the ast-grep half (dry-1 T2, design §4.2)."""

import subprocess
import sys
from pathlib import Path

import yaml  # type: ignore[import-untyped]  # PyYAML 6.0.3, unstubbed (proven at Plan)

_ROOT = Path(__file__).resolve().parents[3]
_AG = _ROOT / "tooling/dry/ast-grep"
_AST_GREP = Path(sys.executable).parent / "ast-grep"  # dev-dep binary in the venv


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


def test_ast_grep_rule_tests_pass() -> None:
    # Behavioural lock (not just structural): actually RUN `ast-grep test` so each
    # rule's valid/invalid corpus (rule-tests/*.yml) is enforced by the suite, not
    # only inside check.sh. Narrow a rule until its `invalid` snippet stops matching
    # and this reds — the string-grep tests above never would.
    assert _AST_GREP.exists(), f"ast-grep dev-dep binary missing: {_AST_GREP}"
    result = subprocess.run(
        [
            str(_AST_GREP),
            "test",
            "-c",
            str(_AG / "sgconfig.yml"),
            "--skip-snapshot-tests",
        ],
        capture_output=True,
        text=True,
        cwd=_ROOT,
    )
    assert result.returncode == 0, result.stdout + result.stderr
