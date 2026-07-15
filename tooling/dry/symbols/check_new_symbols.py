"""W4 docstring ratchet — shrink-only baseline + reasoned ``# dry: skip`` hatches.

A NEW in-scope public symbol (every kind except CONST) must carry a one-line
docstring, be in the committed baseline (legacy debt), or carry a VALID hatch:
a trailing ``# dry: skip -- <reason>`` comment anywhere in the symbol's HEADER
(first decorator line through the signature's closing line — griffe records a
decorated symbol at its first decorator, while the comment physically sits on
the ``def``/``class`` line) with a reason of >= 20 chars (the length floor
alone — every old stub-word denylist entry is shorter, so no denylist). Hatches are
located via ``tokenize`` COMMENT tokens ONLY — a hatch-shaped string literal is
data, not a hatch (string-literal trap, drift-locked in
tests/tooling/dry/test_check_new_symbols.py). Baseline lives at
``tooling/dry/symbols/baseline.json`` (a DIFFERENT file from the jscpd
``tooling/dry/baseline.json``).
"""

import argparse
import ast
import re
import sys
import tokenize
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import cast

from tooling.dry.common.paths import REPO_ROOT, python_files
from tooling.dry.common.ratchet import (
    add_ratchet_modes,
    load_json_baseline,
    refuse_existing_snapshot,
    write_json_baseline,
)
from tooling.dry.symbols.engine import Symbol, SymbolKind, collect_symbols, symbol_id

_DOC_MANDATE_KINDS = frozenset(SymbolKind) - {SymbolKind.CONST}
_MIN_REASON_LEN = 20
_HATCH_RE = re.compile(r"^#\s*dry:\s*skip(?:\s*--\s*(?P<reason>.*\S))?\s*$")
_DEFAULT_BASELINE = Path(__file__).resolve().parent / "baseline.json"
_SCHEMA = 1


class Defect(StrEnum):
    """Ratchet violation flavour — tests assert members, prints read the table."""

    MISSING_DOCSTRING = "missing_docstring"
    BARE_HATCH = "bare_hatch"
    STUB_REASON = "stub_reason"
    DEAD_HATCH = "dead_hatch"


_DEFECT_PROSE: Mapping[Defect, str] = {
    Defect.MISSING_DOCSTRING: (
        "missing docstring (add a first-line docstring or a reasoned hatch)"
    ),
    Defect.BARE_HATCH: "bare hatch — '# dry: skip' needs '-- <reason>'",
    Defect.STUB_REASON: (
        f"stub or short hatch reason (>= {_MIN_REASON_LEN} chars of real why)"
    ),
    Defect.DEAD_HATCH: (
        "dead hatch {file}:{line} — no longer suppresses anything; run "
        "'uv run python -m tooling.dry.symbols.check_new_symbols --prune' and commit"
    ),
}


@dataclass(frozen=True, slots=True)
class Hatch:
    """One ``# dry: skip`` comment token, addressed by (file, line)."""

    file: str
    line: int
    reason: str | None
    col: int


@dataclass(frozen=True, slots=True)
class Violation:
    """One undocumented in-scope symbol with its defect flavour."""

    symbol: Symbol
    defect: Defect


@dataclass(frozen=True, slots=True)
class BaselineFile:
    """The parsed W4 baseline: legacy ids + the last green gate's hatch count."""

    ids: frozenset[str]
    hatches_previous: int


def load_baseline(path: Path) -> BaselineFile:
    """Typed baseline; unknown schema or shape raises, missing file propagates."""
    data = load_json_baseline(path, schema=_SCHEMA)
    undocumented = data.get("undocumented")
    if not isinstance(undocumented, list) or not all(
        isinstance(entry, str) for entry in undocumented
    ):
        # Shape floor (casts owner-pinned): frozenset() over a corrupt string
        # would silently explode it into characters — fail loud instead.
        raise ValueError(f"baseline 'undocumented' must be a list of strings: {path}")
    meta_raw = data.get("meta", {})
    if not isinstance(meta_raw, dict):
        raise ValueError(f"baseline 'meta' must be an object: {path}")
    meta = cast("dict[str, int]", meta_raw)
    return BaselineFile(
        ids=frozenset(cast("list[str]", undocumented)),
        hatches_previous=meta.get("hatches_previous", 0),
    )


def _write_baseline(path: Path, undocumented: Iterable[str], hatches_now: int) -> None:
    write_json_baseline(
        path,
        {
            "schema": _SCHEMA,
            "undocumented": sorted(undocumented),
            "meta": {"hatches_previous": hatches_now},
        },
    )


def _python_files(repo_root: Path) -> list[str]:
    return [p.relative_to(repo_root).as_posix() for p in python_files(repo_root)]


def find_hatches(repo_root: Path, files: Iterable[str]) -> dict[tuple[str, int], Hatch]:
    """Hatch comments via tokenize COMMENT tokens ONLY (string-literal safe)."""
    out: dict[tuple[str, int], Hatch] = {}
    for rel in sorted(set(files)):
        # tokenize.open is PEP 263-aware and defaults to UTF-8 — immune to the
        # C-locale ASCII trap (№11).
        with tokenize.open(repo_root / rel) as handle:
            for token in tokenize.generate_tokens(handle.readline):
                if token.type != tokenize.COMMENT:
                    continue
                match = _HATCH_RE.match(token.string)
                if match is None:
                    continue
                row, col = token.start
                out[(rel, row)] = Hatch(
                    file=rel, line=row, reason=match.group("reason"), col=col
                )
    return out


def _undocumented_mandate(symbols: tuple[Symbol, ...]) -> tuple[Symbol, ...]:
    """In-scope symbols lacking a docstring (CONST exempt) — pure filter."""
    return tuple(
        s
        for s in symbols
        if s.kind in _DOC_MANDATE_KINDS and s.docstring_first_line is None
    )


def _header_spans(
    repo_root: Path, files: Iterable[str]
) -> dict[tuple[str, int], tuple[int, int]]:
    """(file, symbol line) -> (first, last) line of that def/class HEADER.

    griffe records a decorated symbol at its first decorator line; the only line
    a trailing hatch comment can physically sit on is the ``def``/``class`` (or
    closing-signature) line — so a hatch is honoured anywhere in the span.
    """
    spans: dict[tuple[str, int], tuple[int, int]] = {}
    for rel in sorted(set(files)):
        try:
            tree = ast.parse((repo_root / rel).read_text(encoding="utf-8"))
        except SyntaxError:
            # Skip, but never silently — an ignored file must show in the output.
            print(f"symbols ratchet: NOTE — skipped {rel} (syntax error)")
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                start = min([node.lineno, *(dec.lineno for dec in node.decorator_list)])
                end = max(start, node.body[0].lineno - 1)
                spans[(rel, start)] = (start, end)
    return spans


def _hatch_in_span(
    hatches: dict[tuple[str, int], Hatch], file: str, span: tuple[int, int]
) -> Hatch | None:
    start, end = span
    for line in range(start, end + 1):
        hatch = hatches.get((file, line))
        if hatch is not None:
            return hatch
    return None


def _hatch_defect(hatch: Hatch | None) -> Defect | None:
    """None = valid hatch; otherwise the violation flavour."""
    if hatch is None:
        return Defect.MISSING_DOCSTRING
    if hatch.reason is None:
        return Defect.BARE_HATCH
    if len(hatch.reason) < _MIN_REASON_LEN:
        # subsumes the old stub-word list — every stub word was < 20 chars
        return Defect.STUB_REASON
    return None


def render_violation(violation: Violation) -> str:
    """One printable ratchet line: location, qualname, defect prose."""
    s = violation.symbol
    return f"{s.file}:{s.line} {s.qualname} — {_DEFECT_PROSE[violation.defect]}"


def violations(
    repo_root: Path,
    baseline: frozenset[str],
    *,
    symbols: tuple[Symbol, ...] | None = None,
) -> tuple[Violation, ...]:
    """Ratchet violations for new undocumented in-scope symbols."""
    if symbols is None:
        symbols = collect_symbols(repo_root)
    candidates = [
        s for s in _undocumented_mandate(symbols) if symbol_id(s) not in baseline
    ]
    files = {s.file for s in candidates}
    hatches = find_hatches(repo_root, files)
    spans = _header_spans(repo_root, files)
    out: list[Violation] = []
    for s in candidates:
        span = spans.get((s.file, s.line), (s.line, s.line))
        defect = _hatch_defect(_hatch_in_span(hatches, s.file, span))
        if defect is not None:
            out.append(Violation(symbol=s, defect=defect))
    return tuple(sorted(out, key=lambda v: symbol_id(v.symbol)))


def _live_hatch_keys(
    repo_root: Path,
    *,
    symbols: tuple[Symbol, ...] | None = None,
    hatches: dict[tuple[str, int], Hatch] | None = None,
) -> set[tuple[str, int]]:
    """Keys of hatches currently suppressing an undocumented in-scope symbol."""
    if symbols is None:
        symbols = collect_symbols(repo_root)
    if hatches is None:
        hatches = find_hatches(repo_root, _python_files(repo_root))
    mandate = _undocumented_mandate(symbols)
    files = {s.file for s in mandate}
    spans = _header_spans(repo_root, files)
    live: set[tuple[str, int]] = set()
    for s in mandate:
        span = spans.get((s.file, s.line), (s.line, s.line))
        hatch = _hatch_in_span(hatches, s.file, span)
        if hatch is not None:
            live.add((hatch.file, hatch.line))
    return live


def live_hatch_count(
    repo_root: Path, *, symbols: tuple[Symbol, ...] | None = None
) -> int:
    """Hatches currently suppressing an in-scope undocumented symbol."""
    return len(_live_hatch_keys(repo_root, symbols=symbols))


def prune_dead_hatches(
    repo_root: Path, *, symbols: tuple[Symbol, ...] | None = None
) -> list[str]:
    """Delete hatch comments no longer covering an undocumented in-scope symbol."""
    if symbols is None:
        symbols = collect_symbols(repo_root)
    if not symbols:
        # Pruning decides "dead" by NOT finding a covered symbol — on a blind
        # scan that classifies EVERY hatch as dead and mass-rewrites source.
        raise RuntimeError(
            "symbols scan returned nothing — refusing to prune hatches on a blind scan"
        )
    live = _live_hatch_keys(repo_root, symbols=symbols)
    dead_by_file: dict[str, list[Hatch]] = {}
    for key, hatch in find_hatches(repo_root, _python_files(repo_root)).items():
        if key not in live:
            dead_by_file.setdefault(hatch.file, []).append(hatch)
    pruned: list[str] = []
    for file, hatches in sorted(dead_by_file.items()):
        path = repo_root / file
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        for hatch in hatches:
            raw = lines[hatch.line - 1]
            trailing_newline = "\n" if raw.endswith("\n") else ""
            lines[hatch.line - 1] = raw[: hatch.col].rstrip() + trailing_newline
            pruned.append(f"{file}:{hatch.line}")
        path.write_text("".join(lines), encoding="utf-8")
    return sorted(pruned)


def _snapshot(repo_root: Path, baseline_path: Path) -> int:
    if refuse_existing_snapshot(baseline_path, "symbols ratchet"):
        return 1
    symbols = collect_symbols(repo_root)
    ids = sorted(symbol_id(s) for s in _undocumented_mandate(symbols))
    _write_baseline(baseline_path, ids, live_hatch_count(repo_root, symbols=symbols))
    print(f"symbols ratchet: snapshot written — {len(ids)} undocumented ids")
    return 0


def _blind_scan(symbols: tuple[Symbol, ...], baseline_ids: frozenset[str]) -> bool:
    """0 undocumented symbols against a non-empty baseline = broken walk.

    Legacy ids do not all heal in one run; a genuine full heal is the
    owner-reviewed rebaseline flow (delete the file, --snapshot). Mirrors the
    jscpd gate's 0-pairs floor — a scan that sees nothing is never "clean".
    """
    return bool(baseline_ids) and not _undocumented_mandate(symbols)


def _shrink(repo_root: Path, baseline_path: Path) -> int:
    baseline = load_baseline(baseline_path)
    symbols = collect_symbols(repo_root)
    if _blind_scan(symbols, baseline.ids):
        print(
            "symbols ratchet: RED — scan sees 0 undocumented symbols but the "
            "baseline holds ids; broken scan, baseline left untouched"
        )
        return 1
    still_undocumented = {symbol_id(s) for s in _undocumented_mandate(symbols)}
    kept = baseline.ids & still_undocumented
    healed = len(baseline.ids) - len(kept)
    _write_baseline(baseline_path, kept, live_hatch_count(repo_root, symbols=symbols))
    print(f"symbols ratchet: shrunk {healed} healed ids, {len(kept)} remain")
    return 0


def _check(repo_root: Path, baseline_path: Path) -> int:
    baseline = load_baseline(baseline_path)
    symbols = collect_symbols(repo_root)
    if _blind_scan(symbols, baseline.ids):
        print(
            "symbols ratchet: RED — scan sees 0 undocumented symbols but the "
            "baseline holds ids; broken scan, not a clean repo"
        )
        return 1
    out = violations(repo_root, baseline.ids, symbols=symbols)
    # ONE full-tree tokenize scan feeds both the live count and the dead set
    # (it used to run three times per --check).
    all_hatches = find_hatches(repo_root, _python_files(repo_root))
    live = _live_hatch_keys(repo_root, symbols=symbols, hatches=all_hatches)
    hatches_now = len(live)
    delta = hatches_now - baseline.hatches_previous
    print(f"hatches: {hatches_now} (was {baseline.hatches_previous}, {delta:+d})")
    for violation in out:
        print(f"  {render_violation(violation)}")
    # A hatch with no undocumented symbol left under it is dead weight — red
    # with the remediation command; pruning is an explicit LOCAL command now
    # (№10): the gate never rewrites apps/ or libs/ source.
    dead = set(all_hatches) - live
    for file, line in sorted(dead):
        print(f"  {_DEFECT_PROSE[Defect.DEAD_HATCH].format(file=file, line=line)}")
    verdict = "RED" if out or dead else "OK"
    print(f"symbols ratchet: {verdict} ({len(out)} new undocumented)")
    return 1 if out or dead else 0


def _prune(repo_root: Path) -> int:
    try:
        pruned = prune_dead_hatches(repo_root)
    except RuntimeError as exc:
        print(f"symbols ratchet: RED — {exc}")
        return 1
    for entry in pruned:
        print(f"  pruned dead hatch: {entry}")
    print(f"symbols ratchet: pruned {len(pruned)} dead hatches")
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI: W4 ratchet — snapshot / shrink / check / prune."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=None)
    parser.add_argument("--baseline", type=Path, default=_DEFAULT_BASELINE)
    add_ratchet_modes(parser, "snapshot", "shrink", "check", "prune")
    args = parser.parse_args(argv)
    repo_root: Path = args.root if args.root is not None else REPO_ROOT
    if args.snapshot:
        return _snapshot(repo_root, args.baseline)
    if args.shrink:
        return _shrink(repo_root, args.baseline)
    if args.prune:
        return _prune(repo_root)
    return _check(repo_root, args.baseline)


if __name__ == "__main__":
    sys.exit(main())
