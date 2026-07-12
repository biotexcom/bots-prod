"""Probe source 4: feature specs via the index generator's own parser.

Reads spec rows through ``build_feature_index.collect_specs`` — ONE spec
parser for both consumers (№17). FEATURES.md itself is never read: it is
DERIVED from the same specs, and its only unique rows were "no description"
placeholders (false positives, verified at dry-3 Post-work).
"""

from pathlib import Path

from tooling.dry.features.build_feature_index import collect_specs
from tooling.dry.probe.sources import Candidate, ProbeSource, SourceStatus

_SPEC_BASES = ("docs/system/apps", "docs/system/libs")


def health(repo_root: Path) -> SourceStatus:
    """Degraded when no spec file exists under either spec base."""
    for base in _SPEC_BASES:
        root = repo_root / base
        if root.is_dir() and next(root.rglob("*.md"), None) is not None:
            return SourceStatus(source=ProbeSource.FEATURES, ok=True, note="ok")
    return SourceStatus(
        source=ProbeSource.FEATURES,
        ok=False,
        note="no spec files under docs/system/apps|libs",
    )


def find(terms: frozenset[str], repo_root: Path) -> list[Candidate]:
    """Spec rows whose H1 name or description hits any query term."""
    out: list[Candidate] = []
    for row in collect_specs(repo_root):
        searchable = f"{row.name} {row.description or ''}".casefold()
        if any(term in searchable for term in terms):
            out.append(
                Candidate(
                    key=row.name,
                    file=f"docs/system/{row.rel_path}",
                    line=0,
                    context=row.description or row.name,
                    source=ProbeSource.FEATURES,
                    module=None,
                )
            )
    return out
