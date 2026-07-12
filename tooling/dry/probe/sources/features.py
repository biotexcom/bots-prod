"""Probe source 4: feature specs + the generated FEATURES.md.

Greps ``docs/system/apps/**/*.md`` + ``docs/system/libs/**/*.md`` H1 +
first-description-line directly AND merges FEATURES.md rows when the file
exists (C15) — no ordering dependency on the feature-index generator.
"""

import re
from pathlib import Path

from tooling.dry.probe.sources import Candidate, ProbeSource, SourceStatus

_SPEC_BASES = ("docs/system/apps", "docs/system/libs")

_FEATURES_ROW_RE = re.compile(
    r"^\| \[(?P<name>[^\]]+)\]\((?P<link>[^)]+)\) \| (?P<desc>.*?) \|"
)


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


def _h1_name(h1: str) -> str:
    text = h1.removeprefix("# ").strip()
    if "—" in text:
        return text.split("—", 1)[1].strip()
    return text


def _spec_candidates(terms: frozenset[str], repo_root: Path) -> list[Candidate]:
    out: list[Candidate] = []
    for base in (repo_root / "docs/system/apps", repo_root / "docs/system/libs"):
        if not base.is_dir():
            continue
        for spec in sorted(base.rglob("*.md")):
            lines = spec.read_text().splitlines()
            h1 = next((line for line in lines if line.startswith("# ")), "")
            description = (
                next(
                    (
                        line.strip()
                        for line in lines[lines.index(h1) + 1 :]
                        if line.strip()
                    ),
                    "",
                )
                if h1
                else ""
            )
            if description.startswith(("#", "|")):
                description = ""
            searchable = f"{h1} {description}".casefold()
            if h1 and any(term in searchable for term in terms):
                out.append(
                    Candidate(
                        key=_h1_name(h1),
                        file=spec.relative_to(repo_root).as_posix(),
                        line=0,
                        context=description or h1,
                        source=ProbeSource.FEATURES,
                        module=None,
                    )
                )
    return out


def _index_candidates(terms: frozenset[str], repo_root: Path) -> list[Candidate]:
    index = repo_root / "docs/system/FEATURES.md"
    if not index.exists():
        return []
    out: list[Candidate] = []
    for line in index.read_text().splitlines():
        match = _FEATURES_ROW_RE.match(line)
        if match is None:
            continue
        searchable = f"{match.group('name')} {match.group('desc')}".casefold()
        if any(term in searchable for term in terms):
            out.append(
                Candidate(
                    key=match.group("name"),
                    file=f"docs/system/{match.group('link')}",
                    line=0,
                    context=match.group("desc"),
                    source=ProbeSource.FEATURES,
                    module=None,
                )
            )
    return out


def find(terms: frozenset[str], repo_root: Path) -> list[Candidate]:
    """Feature specs (direct grep) + FEATURES.md rows, deduped by file."""
    direct = _spec_candidates(terms, repo_root)
    seen = {candidate.file for candidate in direct}
    merged = direct + [
        candidate
        for candidate in _index_candidates(terms, repo_root)
        if candidate.file not in seen
    ]
    return merged
