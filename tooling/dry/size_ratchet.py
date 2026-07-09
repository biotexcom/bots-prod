"""SIZE-axis ratchet: shrink-only noqa counts + the 1000-line file cap.

The T3 wave absorbed pre-existing C901/PLR091x violations via ``--add-noqa``;
this module locks that debt shrink-only. ``count_noqas``/``overlong_files``
are imported by the pytest drift-lock (tests/tooling/dry/test_size_ratchets.py);
the CLI (``python -m tooling.dry.size_ratchet``) is called by check.sh with
``--shrink`` and once, at adoption, with ``--snapshot``. Counts only ever go
DOWN automatically; raising one is a hand edit, visible in the diff.
"""

import argparse
import json
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

RATCHET_CODES: frozenset[str] = frozenset({"C901", "PLR0912", "PLR0913", "PLR0915"})
# pylint C0302 default; ruff has no file-length rule (ruff#970).
MAX_FILE_LINES = 1000
_SCAN_ROOTS = ("apps", "libs")
_NOQA_RE = re.compile(r"#\s*noqa:([A-Z0-9, ]+)")
_DEFAULT_BASELINE = Path(__file__).resolve().parent / "size-baseline.json"


@dataclass(frozen=True, slots=True)
class SizeBaseline:
    """Committed ratchet state — noqa counts per code + >1000-line allowlist.

    ``noqa`` is a read-only ``Mapping`` so ``frozen=True`` protects the counts from
    in-place mutation, not just attribute rebinding (a shrink builds a fresh dict).
    """

    noqa: Mapping[str, int]
    file_length_allowlist: frozenset[str]


def _scan_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for top in _SCAN_ROOTS:
        base = root / top
        if not base.is_dir():  # unit tests build partial trees under tmp_path
            continue
        files.extend(
            p for p in sorted(base.rglob("*.py")) if "__pycache__" not in p.parts
        )
    return files


def count_noqas(root: Path) -> dict[str, int]:
    """Occurrences of each ratchet code inside ``# noqa:`` directives."""
    counts: dict[str, int] = dict.fromkeys(sorted(RATCHET_CODES), 0)
    for path in _scan_files(root):
        for line in path.read_text().splitlines():
            match = _NOQA_RE.search(line)
            if match is None:
                continue
            for code in match.group(1).split(","):
                if (stripped := code.strip()) in RATCHET_CODES:
                    counts[stripped] += 1
    return counts


def overlong_files(root: Path) -> dict[str, int]:
    """Repo-relative path → line count, for files over ``MAX_FILE_LINES``."""
    return {
        path.relative_to(root).as_posix(): line_count
        for path in _scan_files(root)
        if (line_count := len(path.read_text().splitlines())) > MAX_FILE_LINES
    }


def load_baseline(path: Path) -> SizeBaseline:
    data = json.loads(path.read_text())
    if data.get("schema") != 1:
        raise ValueError(f"unknown size-baseline schema: {data.get('schema')!r}")
    return SizeBaseline(
        noqa=dict(data["noqa"]),
        file_length_allowlist=frozenset(data["file_length_allowlist"]),
    )


def _write(path: Path, noqa: dict[str, int], allowlist: frozenset[str]) -> None:
    payload = {
        "schema": 1,
        "noqa": dict(sorted(noqa.items())),
        "file_length_allowlist": sorted(allowlist),
    }
    path.write_text(json.dumps(payload, indent=2) + "\n")


def _snapshot(root: Path, baseline_path: Path) -> int:
    if baseline_path.exists():
        print(
            f"size ratchet: {baseline_path} exists — rebaseline is an "
            "owner-reviewed commit: delete the file first"
        )
        return 1
    _write(baseline_path, count_noqas(root), frozenset(overlong_files(root)))
    print(f"size ratchet: snapshot written to {baseline_path}")
    return 0


def _shrink(root: Path, baseline_path: Path) -> int:
    baseline = load_baseline(baseline_path)
    counts = count_noqas(root)
    shrunk_codes = {
        code: measured
        for code in RATCHET_CODES
        if (measured := counts.get(code, 0)) < baseline.noqa.get(code, 0)
    }
    healed = baseline.file_length_allowlist - set(overlong_files(root))
    if not shrunk_codes and not healed:
        print("size ratchet: OK (nothing to shrink)")
        return 0
    _write(
        baseline_path,
        {**baseline.noqa, **shrunk_codes},
        baseline.file_length_allowlist - healed,
    )
    details = [f"{code} → {new}" for code, new in sorted(shrunk_codes.items())]
    details += [f"allowlist -{name}" for name in sorted(healed)]
    print(f"size ratchet: shrunk {', '.join(details)}")
    return 0


def _check(root: Path, baseline_path: Path) -> int:
    baseline = load_baseline(baseline_path)
    counts = count_noqas(root)
    grew = False
    for code in sorted(RATCHET_CODES):
        measured, allowed = counts.get(code, 0), baseline.noqa.get(code, 0)
        verdict = "OK" if measured <= allowed else "GREW"
        grew = grew or measured > allowed
        print(f"size ratchet: {code} {measured}/{allowed} {verdict}")
    fresh = set(overlong_files(root)) - baseline.file_length_allowlist
    if fresh:
        grew = True
        print(f"size ratchet: new >{MAX_FILE_LINES}-line files: {sorted(fresh)}")
    return 1 if grew else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, default=_DEFAULT_BASELINE)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--snapshot", action="store_true")
    mode.add_argument("--shrink", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[2]
    if args.snapshot:
        return _snapshot(root, args.baseline)
    if args.shrink:
        return _shrink(root, args.baseline)
    return _check(root, args.baseline)


if __name__ == "__main__":
    sys.exit(main())
