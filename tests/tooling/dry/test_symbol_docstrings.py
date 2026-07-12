"""W4 trigger (a): every suite run reds on a new undocumented in-scope symbol."""

import re
import subprocess
from pathlib import Path

import pytest

from tooling.dry.symbols.check_new_symbols import (
    load_baseline,
    render_violation,
    violations,
)

_ROOT = Path(__file__).resolve().parents[3]
_BASELINE = _ROOT / "tooling/dry/symbols/baseline.json"


def test_no_new_undocumented_public_symbols() -> None:
    baseline = load_baseline(_BASELINE)
    out = violations(_ROOT, baseline=baseline.ids)
    assert not out, (
        "new public symbols need a first-line docstring or a reasoned hatch "
        "(`# dry: skip -- <why, >=20 chars>`):\n"
        + "\n".join(render_violation(v) for v in out)
    )


def test_independent_docstring_band() -> None:
    # Order-of-magnitude tripwire from an INDEPENDENT parser (ruff, Rust AST):
    # catches PARTIAL engine blindness the 0-floors cannot see (design §4.30).
    # Semantics differ by design (ruff counts D100/D104/D105/D107 + handlers/
    # providers the engine excludes) — band, not equality.
    baseline = load_baseline(_BASELINE)
    if not baseline.ids:
        pytest.skip("empty baseline — band undefined")
    proc = subprocess.run(
        [
            "uv",
            "run",
            "ruff",
            "check",
            "apps",
            "libs",
            "--select",
            "D1",
            "--statistics",
            "--exit-zero",
        ],
        cwd=_ROOT,
        capture_output=True,
        text=True,
    )
    match = re.search(r"Found (\d+) errors", proc.stdout)
    assert match is not None, proc.stdout + proc.stderr
    ruff_count = int(match.group(1))
    engine_count = len(violations(_ROOT, baseline=frozenset()))
    assert ruff_count > 0 and engine_count > 0
    assert 0.2 <= engine_count / ruff_count <= 5.0, (
        f"engine {engine_count} vs ruff {ruff_count} — partial blindness?"
    )
