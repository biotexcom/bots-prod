"""W4 trigger (a): every suite run reds on a new undocumented in-scope symbol."""

from pathlib import Path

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
