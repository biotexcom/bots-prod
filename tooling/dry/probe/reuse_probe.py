"""The 4-source design-time reuse probe (dry-3 row 4).

Pipeline: split the concept query → glossary-expand (RU→EN) → each source's
``find`` → merge/dedupe → liveness-rank → print two halves (similar
symbols / similar FEATURES) with an honest truncation line → catalog-card
pointers for carded hits → duplicate-family radar (unless ``--no-radar``) →
bump the KPI runs counter. Exit 0 ALWAYS —
'nothing found' printed is a valid report (the hook gates the SECTION being
present in the design doc, not the probe's verdict).

A 5th source (semantic search, dry-4) pours into ``_SOURCES``.
"""

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from tooling.dry.common.git import run_git
from tooling.dry.common.paths import REPO_ROOT
from tooling.dry.probe import clusters, kpi
from tooling.dry.probe.glossary import GlossaryRow, expand, parse_glossary
from tooling.dry.probe.sources import (
    Candidate,
    ProbeSource,
    SourceModule,
    SourceStatus,
)
from tooling.dry.probe.sources import features as features_source
from tooling.dry.probe.sources import live_code as live_code_source
from tooling.dry.probe.sources import registry as registry_source
from tooling.dry.probe.sources import symbols as symbols_source
from tooling.dry.registry.cards import parse_cards

_SOURCES: Mapping[ProbeSource, SourceModule] = {
    ProbeSource.SYMBOLS: symbols_source,
    ProbeSource.REGISTRY: registry_source,
    ProbeSource.LIVE_CODE: live_code_source,
    ProbeSource.FEATURES: features_source,
}
_DEFAULT_GLOSSARY = REPO_ROOT / ".claude/skills/dry/SKILL.md"


def _last_modified_unix(repo_root: Path, file: str) -> int | None:
    stamp = (run_git(repo_root, "log", "-1", "--format=%at", "--", file) or "").strip()
    return int(stamp) if stamp.isdigit() else None


def rank(
    cands: list[Candidate],
    consumers: dict[str, int],
    repo_root: Path,
    top: int,
    *,
    use_recency: bool = True,
) -> list[Candidate]:
    """C2 sort key: (-consumers, -last_modified_unix, key), recency for 3×top."""

    def consumer_count(candidate: Candidate) -> int:
        return consumers.get(candidate.module or "", 0)

    by_consumers = sorted(cands, key=lambda c: (-consumer_count(c), c.key))
    if not use_recency:  # git unavailable — caller printed the liveness line
        return by_consumers[:top]
    recency = {
        candidate: _last_modified_unix(repo_root, candidate.file) or 0
        for candidate in by_consumers[: 3 * top]
    }
    ranked = sorted(
        by_consumers,
        key=lambda c: (-consumer_count(c), -recency.get(c, 0), c.key),
    )
    return ranked[:top]


def _line_for(candidate: Candidate) -> str:
    location = (
        candidate.file
        if candidate.line == 0
        else (f"{candidate.file}:{candidate.line}")
    )
    return (
        f"  [{candidate.source}] `{candidate.key}` — {candidate.context} · {location}"
    )


def _print_half(title: str, shown: Sequence[Candidate], raw_total: int) -> None:
    print(f"== {title} ==")
    if not shown:
        print("  nothing found")
        return
    for candidate in shown:
        print(_line_for(candidate))
    if raw_total > len(shown):
        print(f"  showing {len(shown)} of {raw_total} raw matches")


def _print_cards(
    shown: Sequence[Candidate], skill_dir: Path, repo_root: Path
) -> None:
    """Point at the card shard of every shown hit whose module has a card."""
    matched: dict[str, str] = {}
    for card in parse_cards(skill_dir):
        for candidate in shown:
            module = candidate.module or ""
            if module == card.key or module.startswith(card.key + "."):
                matched.setdefault(card.key, card.file)
    if not matched:
        return
    try:
        shard_dir = skill_dir.relative_to(repo_root)
    except ValueError:
        shard_dir = skill_dir
    print("== catalog cards ==")
    for key, filename in sorted(matched.items()):
        print(f"  card `{key}` → {shard_dir / filename}")


def _print_radar(repo_root: Path, areas: Sequence[str]) -> None:
    result = clusters.run_radar(repo_root)
    if result.pairs is None:
        print(f"duplicate-families radar unavailable — {result.note}")
        return
    fams = clusters.families(result.pairs, areas)
    print("== duplicate families in your area ==")
    print(clusters.render_report(fams, areas))


def _glossary_rows(path: Path) -> tuple[GlossaryRow, ...]:
    return parse_glossary(path) if path.exists() else ()


def _print_sources_line(
    statuses: Mapping[ProbeSource, SourceStatus],
    glossary_rows: tuple[GlossaryRow, ...],
    glossary_path: Path,
) -> None:
    """One status line per run — a degraded source shows in EVERY pasted report."""
    segments = [
        f"{source} ok" if status.ok else f"{source} {status.note}"
        for source, status in statuses.items()
    ]
    glossary_segment = (
        f"glossary {len(glossary_rows)} rows"
        if glossary_rows
        else f"glossary EMPTY ({glossary_path})"
    )
    print("SOURCES: " + " · ".join([*segments, glossary_segment]))


def main(argv: list[str] | None = None) -> int:
    """CLI: the 4-source design-time reuse probe."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    parser.add_argument("--top", type=int, default=7)
    parser.add_argument("--area", action="append", default=[])
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    parser.add_argument("--glossary", type=Path, default=_DEFAULT_GLOSSARY)
    parser.add_argument("--no-radar", action="store_true")
    args = parser.parse_args(argv)
    repo_root: Path = args.root
    glossary_rows = _glossary_rows(args.glossary)
    statuses = {source: module.health(repo_root) for source, module in _SOURCES.items()}
    _print_sources_line(statuses, glossary_rows, args.glossary)
    terms = expand(args.query.split(), glossary_rows)
    merged: dict[tuple[ProbeSource, str, str, int], Candidate] = {}
    for source, module in _SOURCES.items():
        if not statuses[source].ok:  # a not-ok find() may raise — skip, stay exit-0
            continue
        for candidate in module.find(terms, repo_root):
            merged.setdefault(
                (candidate.source, candidate.key, candidate.file, candidate.line),
                candidate,
            )
    candidates = list(merged.values())
    symbol_half = [c for c in candidates if c.source is not ProbeSource.FEATURES]
    features_half = sorted(
        (c for c in candidates if c.source is ProbeSource.FEATURES),
        key=lambda c: c.key,
    )
    consumers = registry_source.consumers_by_module(repo_root)
    use_recency = run_git(repo_root, "rev-parse", "HEAD") is not None
    if not use_recency:
        print("liveness: git recency unavailable — ranking by consumers only")
    shown_symbols = rank(
        symbol_half, consumers, repo_root, args.top, use_recency=use_recency
    )
    _print_half("similar symbols", shown_symbols, len(symbol_half))
    _print_half("similar FEATURES", features_half[: args.top], len(features_half))
    _print_cards(shown_symbols, args.glossary.parent, repo_root)
    if not candidates:
        print("nothing found")
    if not args.no_radar:
        _print_radar(repo_root, args.area)
    kpi_path = repo_root / "tooling/dry/probe/kpi.json"
    if kpi_path.exists():
        kpi.bump_runs(kpi_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
