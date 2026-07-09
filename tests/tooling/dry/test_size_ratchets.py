"""SIZE-axis ratchets: shrink-only noqa counts + file-length lock (dry-1 T4)."""

import json
from pathlib import Path

from tooling.dry.size_ratchet import (
    MAX_FILE_LINES,
    RATCHET_CODES,
    count_noqas,
    load_baseline,
    overlong_files,
)

_ROOT = Path(__file__).resolve().parents[3]
_BASELINE = _ROOT / "tooling/dry/size-baseline.json"


def test_noqa_counts_do_not_grow() -> None:
    baseline = load_baseline(_BASELINE)
    counts = count_noqas(_ROOT)
    for code in RATCHET_CODES:
        assert counts.get(code, 0) <= baseline.noqa[code], (
            f"{code}: new `# noqa: {code}` added — fix the code instead of "
            "suppressing (shrink-only ratchet, tooling/dry/README.md)"
        )


def test_no_file_exceeds_cap_outside_allowlist() -> None:
    baseline = load_baseline(_BASELINE)
    violators = overlong_files(_ROOT)
    fresh = set(violators) - set(baseline.file_length_allowlist)
    assert not fresh, f">{MAX_FILE_LINES}-line files (split them): {sorted(fresh)}"


def test_allowlist_entries_still_violate() -> None:
    # shrink-only hygiene: a healed file must leave the allowlist (check.sh --shrink)
    violators = overlong_files(_ROOT)
    baseline = load_baseline(_BASELINE)
    stale = set(baseline.file_length_allowlist) - set(violators)
    assert not stale, f"healed — run check.sh (--shrink) to drop: {sorted(stale)}"


def test_counting_is_per_code_occurrence(tmp_path: Path) -> None:
    pkg = tmp_path / "apps"
    pkg.mkdir()
    (pkg / "m.py").write_text(
        "def f():  # noqa: C901, PLR0915\n    pass\ndef g():  # noqa: C901\n    pass\n"
    )
    counts = count_noqas(tmp_path)
    assert counts["C901"] == 2
    assert counts["PLR0915"] == 1


def test_snapshot_refuses_overwrite(tmp_path: Path) -> None:
    import subprocess
    import sys

    target = tmp_path / "b.json"
    target.write_text(json.dumps({"schema": 1}))
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "tooling.dry.size_ratchet",
            "--snapshot",
            "--baseline",
            str(target),
        ],
        capture_output=True,
        text=True,
        cwd=_ROOT,
        check=False,
    )
    assert proc.returncode == 1
    assert "exists" in proc.stdout + proc.stderr
