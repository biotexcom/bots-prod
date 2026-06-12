"""Drift-locks: every start_cli_normalization call site passes advisor= and an
English ACTION key that exists in the actions rule table (design §9)."""

import re
from pathlib import Path

_HANDLERS = Path("potential/features/potential_pipeline/handlers")
_RULES_TABLE = Path(
    "docs/potential/system/normalizer/potential-normalizer-actions.md"
)


def _call_sites() -> list[Path]:
    return [
        p
        for p in _HANDLERS.rglob("*.py")
        if "start_cli_normalization(" in p.read_text()
    ]


def test_every_call_site_passes_advisor() -> None:
    missing = [
        str(p) for p in _call_sites() if "advisor=" not in p.read_text()
    ]
    assert not missing, f"call sites without advisor=: {missing}"


def test_action_keys_match_rules_table() -> None:
    table_keys = {
        line.split("|")[1].strip()
        for line in _RULES_TABLE.read_text().splitlines()
        if line.startswith("|")
        and not line.startswith("| ACTION")
        and not line.startswith("|---")
    }
    # Capture every quoted literal on an `event_context=` line — covers the
    # conditional in verdict_treatment_flow.py
    # (`event_context="treatment addition" if existing_text else "new treatment"`).
    code_keys: set[str] = set()
    for p in _call_sites():
        for line in p.read_text().splitlines():
            if "event_context=" in line:
                code_keys |= set(re.findall(r'"([^"]+)"', line))
    assert code_keys == table_keys, (
        f"only in code: {code_keys - table_keys}; "
        f"only in table: {table_keys - code_keys}"
    )
