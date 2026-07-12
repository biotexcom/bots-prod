"""Generator for docs/system/dry-symbols/ — one shard per package.

Regen mode (no flags) prints the delta vs the last commit plus per-shard stats
and always exits 0 (lockfile behaviour, staged by check.sh). ``--check``
re-renders in memory and compares against the on-disk shards EXCLUDING the
volatile ``<!-- generated:`` header line — exit 1 on any drift, missing
or extra shard. Shards of vanished packages are deleted on regen.
Machine consumers never parse these shards — they call
``engine.collect_symbols()`` live (the shards are display artifacts).
"""

import argparse
import re
import sys
from collections.abc import Sequence
from pathlib import Path

from tooling.dry.common.generated import comparable_lines
from tooling.dry.common.git import run_git
from tooling.dry.common.paths import REPO_ROOT
from tooling.dry.symbols.engine import Symbol, SymbolKind, collect_symbols

_ROW_RE = re.compile(r"^`(?P<sig>[^`]+)`(?: — .*)? · `(?P<loc>[^`]+)`$")
_CONST_VALUE_MAX = 60
_FIXED_SECTIONS: tuple[tuple[str, SymbolKind], ...] = (
    ("types", SymbolKind.VALUE_TYPE),
    ("errors", SymbolKind.ERROR),
    ("services", SymbolKind.SERVICE_CLASS),
    ("constants", SymbolKind.CONST),
)


def _short_sha(repo_root: Path) -> str:
    return (run_git(repo_root, "rev-parse", "--short", "HEAD") or "").strip() or (
        "0000000"
    )


def _display_signature(symbol: Symbol) -> str:
    if symbol.kind is not SymbolKind.CONST:
        return symbol.signature
    value = symbol.value or ""
    if len(value) > _CONST_VALUE_MAX:  # display-only truncation
        value = value[:_CONST_VALUE_MAX] + "…"
    return f"{symbol.qualname} = {value}"


def _row(symbol: Symbol) -> str:
    doc = f" — {symbol.docstring_first_line}" if symbol.docstring_first_line else ""
    return f"`{_display_signature(symbol)}`{doc} · `{symbol.file}:{symbol.line}`"


def _verb(symbol: Symbol) -> str:
    return symbol.qualname.split(".")[-1].split("_")[0]


def _sorted_rows(symbols: Sequence[Symbol]) -> list[str]:
    return [_row(s) for s in sorted(symbols, key=_display_signature)]


def render_shard(package: str, symbols: Sequence[Symbol], sha: str) -> str:
    """One shard: verb sections → other verbs → types/errors/services/constants."""
    documented = sum(1 for s in symbols if s.docstring_first_line)
    lines = [
        f"# dry symbols — {package} — GENERATED, do not edit",
        "<!-- regenerate: uv run python -m tooling.dry.symbols.build_symbols -->",
        f"<!-- generated: {sha} · symbols {len(symbols)} · documented {documented}"
        f" · undocumented {len(symbols) - documented} -->",
    ]
    by_verb: dict[str, list[Symbol]] = {}
    for s in symbols:
        if s.kind in (SymbolKind.FUNC, SymbolKind.METHOD):
            by_verb.setdefault(_verb(s), []).append(s)
    singletons = [group[0] for group in by_verb.values() if len(group) == 1]
    row_count = 0
    for verb in sorted(v for v, group in by_verb.items() if len(group) >= 2):
        rows = _sorted_rows(by_verb[verb])
        row_count += len(rows)
        lines += ["", f"## {verb}", *rows]
    if singletons:
        singleton_rows = _sorted_rows(singletons)
        row_count += len(singleton_rows)
        lines += ["", "## other verbs", *singleton_rows]
    for title, kind in _FIXED_SECTIONS:
        rows = _sorted_rows([s for s in symbols if s.kind is kind])
        row_count += len(rows)
        lines += ["", f"## {title}", *rows]
    assert row_count == len(symbols), (
        f"render_shard rendered {row_count} of {len(symbols)} symbols — "
        "a SymbolKind member is missing from the section map"
    )
    return "\n".join(lines) + "\n"


def _by_package(repo_root: Path) -> dict[str, list[Symbol]]:
    groups: dict[str, list[Symbol]] = {}
    for s in collect_symbols(repo_root):
        groups.setdefault(s.package, []).append(s)
    return groups


def _render_all(repo_root: Path) -> dict[str, str]:
    sha = _short_sha(repo_root)
    return {
        package: render_shard(package, group, sha)
        for package, group in _by_package(repo_root).items()
    }


def write_shards(repo_root: Path, out_dir: Path) -> None:
    """Regen: write every package shard, delete shards of vanished packages."""
    out_dir.mkdir(parents=True, exist_ok=True)
    groups = _by_package(repo_root)
    sha = _short_sha(repo_root)
    for existing in sorted(out_dir.glob("*.md")):
        if existing.stem not in groups:
            existing.unlink()
            print(f"{existing.stem}: shard removed (package gone)")
    for package, group in sorted(groups.items()):
        text = render_shard(package, group, sha)
        (out_dir / f"{package}.md").write_text(text, encoding="utf-8")
        documented = sum(1 for s in group if s.docstring_first_line)
        print(
            f"{package}: symbols {len(group)} · documented {documented}"
            f" · undocumented {len(group) - documented}"
            f" · lines {len(text.splitlines())}"
        )


def check_shards(repo_root: Path, out_dir: Path) -> int:
    """0 when on-disk shards match an in-memory regen (volatile lines excluded)."""
    fresh = _render_all(repo_root)
    on_disk = {p.stem: p for p in out_dir.glob("*.md")} if out_dir.is_dir() else {}
    drifted = [f"{pkg}: shard missing" for pkg in sorted(fresh.keys() - on_disk.keys())]
    drifted += [
        f"{pkg}: extra shard (package gone)"
        for pkg in sorted(on_disk.keys() - fresh.keys())
    ]
    for pkg in sorted(fresh.keys() & on_disk.keys()):
        on_disk_text = on_disk[pkg].read_text(encoding="utf-8")
        if comparable_lines(fresh[pkg]) != comparable_lines(on_disk_text):
            drifted.append(f"{pkg}: shard drifted (hand edit or stale regen)")
    for line in drifted:
        print(line)
    print(f"symbols --check: {'DRIFT' if drifted else 'OK'} ({len(fresh)} shards)")
    return 1 if drifted else 0


def _row_keys(text: str) -> set[tuple[str, str]]:
    """Delta keys per row: (signature, file) — line numbers excluded."""
    keys: set[tuple[str, str]] = set()
    for line in text.splitlines():
        match = _ROW_RE.match(line)
        if match is not None:
            keys.add((match.group("sig"), match.group("loc").rsplit(":", 1)[0]))
    return keys


def print_delta(repo_root: Path, out_dir: Path) -> None:
    """Fresh rows minus the git-HEAD shard rows; missing HEAD blob → all new."""
    if run_git(repo_root, "rev-parse", "HEAD") is None:
        # No repo / no HEAD: "every row is new" would be a plausible-looking
        # lie — say the delta is unknown instead (№9).
        print("delta unknown (git unavailable) — skipping")
        return
    fresh = _render_all(repo_root)
    new: list[str] = []
    for package, text in sorted(fresh.items()):
        shard_path = (out_dir / f"{package}.md").resolve()
        root = repo_root.resolve()
        # out_dir outside the tree (test harness) → no HEAD blob → all rows new
        rel = (
            shard_path.relative_to(root).as_posix()
            if shard_path.is_relative_to(root)
            else None
        )
        head_keys: set[tuple[str, str]] = set()
        if rel is not None:
            shown = run_git(repo_root, "show", f"HEAD:{rel}")
            if shown is not None:
                head_keys = _row_keys(shown)
        new += [
            f"{package}: `{sig}` · {file}"
            for sig, file in sorted(_row_keys(text) - head_keys)
        ]
    print(f"new symbols since last commit: {len(new)}")
    for line in new:
        print(f"  {line}")


def main(argv: list[str] | None = None) -> int:
    """CLI: regen the per-package symbol shards, or --check them."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)
    repo_root = REPO_ROOT
    out_dir: Path = (
        args.out if args.out is not None else repo_root / "docs/system/dry-symbols"
    )
    if args.check:
        return check_shards(repo_root, out_dir)
    print_delta(repo_root, out_dir)
    write_shards(repo_root, out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
