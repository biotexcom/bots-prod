"""W4 docstring ratchet — shrink-only baseline + reasoned ``# dry: skip`` hatches.

A NEW in-scope public symbol (every kind except CONST) must carry a one-line
docstring, be in the committed baseline (legacy debt), or carry a VALID hatch:
a trailing ``# dry: skip -- <reason>`` comment anywhere in the symbol's HEADER
(first decorator line through the signature's closing line — griffe records a
decorated symbol at its first decorator, while the comment physically sits on
the ``def``/``class`` line) with a non-stub reason of >= 20 chars. Hatches are
located via ``tokenize`` COMMENT tokens ONLY — a hatch-shaped string literal is
data, not a hatch (§4.10 canary trap). Baseline lives at
``tooling/dry/symbols/baseline.json`` (distinct from the jscpd
``tooling/dry/baseline.json`` — review m13).
"""

import argparse
import ast
import json
import re
import sys
import tokenize
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from tooling.dry.symbols.engine import SymbolKind, collect_symbols, symbol_id

_DOC_MANDATE_KINDS = frozenset(SymbolKind) - {SymbolKind.CONST}
_STUB_REASONS = frozenset({"temp", "todo", "wip", "later", "fixme", "fix me"})
_MIN_REASON_LEN = 20
_HATCH_RE = re.compile(r"^#\s*dry:\s*skip(?:\s*--\s*(?P<reason>.*\S))?\s*$")
_SCAN_ROOTS = ("apps", "libs")
_DEFAULT_BASELINE = Path(__file__).resolve().parent / "baseline.json"
_SCHEMA = 1


@dataclass(frozen=True, slots=True)
class Hatch:
    """One ``# dry: skip`` comment token, addressed by (file, line)."""

    file: str
    line: int
    reason: str | None
    col: int


def load_baseline(path: Path) -> frozenset[str]:
    """Baseline symbol ids; unknown schema raises, missing file propagates."""
    data = json.loads(path.read_text())
    if data.get("schema") != _SCHEMA:
        raise ValueError(f"unknown symbols-baseline schema: {data.get('schema')!r}")
    return frozenset(data["undocumented"])


def _load_meta(path: Path) -> dict[str, int]:
    data = json.loads(path.read_text())
    meta: dict[str, int] = data.get("meta", {})
    return meta


def _write_baseline(
    path: Path, undocumented: Iterable[str], meta: dict[str, int]
) -> None:
    payload = {
        "schema": _SCHEMA,
        "undocumented": sorted(undocumented),
        "meta": meta,
    }
    path.write_text(json.dumps(payload, indent=2) + "\n")


def _python_files(repo_root: Path) -> list[str]:
    files: list[str] = []
    for top in _SCAN_ROOTS:
        base = repo_root / top
        if not base.is_dir():
            continue
        files += [
            p.relative_to(repo_root).as_posix()
            for p in sorted(base.rglob("*.py"))
            if "__pycache__" not in p.parts
        ]
    return files


def find_hatches(repo_root: Path, files: Iterable[str]) -> dict[tuple[str, int], Hatch]:
    """Hatch comments via tokenize COMMENT tokens ONLY (string-literal safe)."""
    out: dict[tuple[str, int], Hatch] = {}
    for rel in sorted(set(files)):
        with (repo_root / rel).open() as handle:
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


def _undocumented_mandate(repo_root: Path) -> list[tuple[str, int, str, str]]:
    """(file, line, qualname, id) of in-scope symbols lacking a docstring."""
    return [
        (s.file, s.line, s.qualname, symbol_id(s))
        for s in collect_symbols(repo_root)
        if s.kind in _DOC_MANDATE_KINDS and s.docstring_first_line is None
    ]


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
            tree = ast.parse((repo_root / rel).read_text())
        except SyntaxError:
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


def _hatch_defect(hatch: Hatch | None) -> str | None:
    """None = valid hatch; otherwise the violation flavour."""
    if hatch is None:
        return "missing docstring (add a one-line EN docstring or a reasoned hatch)"
    if hatch.reason is None:
        return "bare hatch — '# dry: skip' needs '-- <reason>'"
    if (
        len(hatch.reason) < _MIN_REASON_LEN
        or hatch.reason.strip().lower() in _STUB_REASONS
    ):
        return f"stub or short hatch reason ({hatch.reason!r})"
    return None


def violations(repo_root: Path, baseline: frozenset[str]) -> list[str]:
    """Human-readable ratchet violations for new undocumented in-scope symbols."""
    candidates = [
        row for row in _undocumented_mandate(repo_root) if row[3] not in baseline
    ]
    files = {file for file, _, _, _ in candidates}
    hatches = find_hatches(repo_root, files)
    spans = _header_spans(repo_root, files)
    out: list[str] = []
    for file, line, qualname, _ in candidates:
        span = spans.get((file, line), (line, line))
        defect = _hatch_defect(_hatch_in_span(hatches, file, span))
        if defect is not None:
            out.append(f"{file}:{line} {qualname} — {defect}")
    return sorted(out)


def _live_hatch_keys(repo_root: Path) -> set[tuple[str, int]]:
    """Keys of hatches currently suppressing an undocumented in-scope symbol."""
    mandate = _undocumented_mandate(repo_root)
    files = {file for file, _, _, _ in mandate}
    hatches = find_hatches(repo_root, _python_files(repo_root))
    spans = _header_spans(repo_root, files)
    live: set[tuple[str, int]] = set()
    for file, line, _, _ in mandate:
        span = spans.get((file, line), (line, line))
        hatch = _hatch_in_span(hatches, file, span)
        if hatch is not None:
            live.add((hatch.file, hatch.line))
    return live


def live_hatch_count(repo_root: Path) -> int:
    """Hatches currently suppressing an in-scope undocumented symbol."""
    return len(_live_hatch_keys(repo_root))


def prune_dead_hatches(repo_root: Path) -> list[str]:
    """Delete hatch comments no longer covering an undocumented in-scope symbol."""
    if not collect_symbols(repo_root):
        # Pruning decides "dead" by NOT finding a covered symbol — on a blind
        # scan that classifies EVERY hatch as dead and mass-rewrites source.
        raise RuntimeError(
            "symbols scan returned nothing — refusing to prune hatches on a blind scan"
        )
    live = _live_hatch_keys(repo_root)
    dead_by_file: dict[str, list[Hatch]] = {}
    for key, hatch in find_hatches(repo_root, _python_files(repo_root)).items():
        if key not in live:
            dead_by_file.setdefault(hatch.file, []).append(hatch)
    pruned: list[str] = []
    for file, hatches in sorted(dead_by_file.items()):
        path = repo_root / file
        lines = path.read_text().splitlines(keepends=True)
        for hatch in hatches:
            raw = lines[hatch.line - 1]
            trailing_newline = "\n" if raw.endswith("\n") else ""
            lines[hatch.line - 1] = raw[: hatch.col].rstrip() + trailing_newline
            pruned.append(f"{file}:{hatch.line}")
        path.write_text("".join(lines))
    return sorted(pruned)


def _snapshot(repo_root: Path, baseline_path: Path) -> int:
    if baseline_path.exists():
        print(
            f"symbols ratchet: {baseline_path} exists — rebaseline is an "
            "owner-reviewed commit: delete the file first"
        )
        return 1
    ids = sorted(row[3] for row in _undocumented_mandate(repo_root))
    _write_baseline(
        baseline_path, ids, {"hatches_previous": live_hatch_count(repo_root)}
    )
    print(f"symbols ratchet: snapshot written — {len(ids)} undocumented ids")
    return 0


def _blind_scan(repo_root: Path, baseline: frozenset[str]) -> bool:
    """0 undocumented symbols against a non-empty baseline = broken walk.

    582 legacy ids do not all heal in one run; a genuine full heal is the
    owner-reviewed rebaseline flow (delete the file, --snapshot). Mirrors the
    jscpd gate's 0-pairs floor — a scan that sees nothing is never "clean".
    """
    return bool(baseline) and not _undocumented_mandate(repo_root)


def _shrink(repo_root: Path, baseline_path: Path) -> int:
    baseline = load_baseline(baseline_path)
    if _blind_scan(repo_root, baseline):
        print(
            "symbols ratchet: RED — scan sees 0 undocumented symbols but the "
            "baseline holds ids; broken scan, baseline left untouched"
        )
        return 1
    still_undocumented = {row[3] for row in _undocumented_mandate(repo_root)}
    kept = baseline & still_undocumented
    healed = len(baseline) - len(kept)
    _write_baseline(
        baseline_path, kept, {"hatches_previous": live_hatch_count(repo_root)}
    )
    print(f"symbols ratchet: shrunk {healed} healed ids, {len(kept)} remain")
    return 0


def _check(repo_root: Path, baseline_path: Path) -> int:
    baseline = load_baseline(baseline_path)
    if _blind_scan(repo_root, baseline):
        print(
            "symbols ratchet: RED — scan sees 0 undocumented symbols but the "
            "baseline holds ids; broken scan, not a clean repo"
        )
        return 1
    out = violations(repo_root, baseline)
    hatches_now = live_hatch_count(repo_root)
    previous = _load_meta(baseline_path).get("hatches_previous", 0)
    delta = hatches_now - previous
    print(f"hatches: {hatches_now} (was {previous}, {delta:+d})")
    for line in out:
        print(f"  {line}")
    print(f"symbols ratchet: {'RED' if out else 'OK'} ({len(out)} new undocumented)")
    return 1 if out else 0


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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=None)
    parser.add_argument("--baseline", type=Path, default=_DEFAULT_BASELINE)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--snapshot", action="store_true")
    mode.add_argument("--shrink", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--prune", action="store_true")
    args = parser.parse_args(argv)
    repo_root: Path = (
        args.root if args.root is not None else Path(__file__).resolve().parents[3]
    )
    if args.snapshot:
        return _snapshot(repo_root, args.baseline)
    if args.shrink:
        return _shrink(repo_root, args.baseline)
    if args.prune:
        return _prune(repo_root)
    return _check(repo_root, args.baseline)


if __name__ == "__main__":
    sys.exit(main())
