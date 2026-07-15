"""Every E2E scenario module carries a module-level timeout marker (testing.md
§19) — a hung await otherwise wedges the whole xdist worker. Class-closing:
new scenario modules are caught automatically (ф5а carried finding 6)."""

from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_GLOBS = ("tests/apps/*/scenarios/test_*.py", "tests/mock_server/tests/test_e2e*.py")


def test_every_scenario_module_declares_a_timeout() -> None:
    missing = [
        str(p.relative_to(_ROOT))
        for pattern in _GLOBS
        for p in sorted(_ROOT.glob(pattern))
        if "pytest.mark.timeout" not in p.read_text(encoding="utf-8")
    ]
    assert not missing, f"scenario modules without pytest.mark.timeout: {missing}"
