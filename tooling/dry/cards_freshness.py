"""Card freshness back wall — re-attestation gate (dry-3 row 6, seed pin).

A stamped card (``Card scope:`` line) is STALE when any of its scope paths
changed after its verified sha (``git log <sha>..HEAD -- <paths>`` non-empty)
— the card's claims were verified against code that has since moved — or when
a scope path no longer exists on disk (git log against a deleted path stays
empty forever, which would otherwise keep the card eternally "fresh"). Cards
without the line are "unstamped" (no back wall). ``--check`` is the gate's
failing mode: one stale card exits non-zero, so check.sh step 7c stays red until
that card is re-read against its scope paths and restamped.
"""

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

from tooling.dry.common.git import run_git
from tooling.dry.common.paths import REPO_ROOT
from tooling.dry.registry.cards import Card, CardScope, parse_cards

_SKILL_DIR = REPO_ROOT / ".claude/skills/dry"


@dataclass(frozen=True, slots=True)
class StaleEntry:
    """One stale card with the concrete reason it needs a restamp."""

    card: Card
    reason: str  # "changed since <sha>" | "path gone: <p>"


@dataclass(frozen=True, slots=True)
class FreshnessReport:
    """Every card, bucketed: stale / fresh / unstamped."""

    stale: tuple[StaleEntry, ...]
    fresh: tuple[Card, ...]
    unstamped: tuple[Card, ...]


def _is_stale(repo_root: Path, scope: CardScope) -> bool:
    out = run_git(
        repo_root,
        "log",
        "--oneline",
        f"{scope.sha}..HEAD",
        "--",
        *scope.paths,
    )
    # unknown sha (rebased away / fixture) or no repo also needs a restamp → stale
    return out is None or bool(out.strip())


def check_freshness(repo_root: Path, skill_dir: Path) -> FreshnessReport:
    """Bucket every card by its scope-paths change history since its stamp."""
    stale: list[StaleEntry] = []
    fresh: list[Card] = []
    unstamped: list[Card] = []
    for card in parse_cards(skill_dir):
        if card.scope is None:
            unstamped.append(card)
            continue
        # A vanished scope path makes `git log <sha>..HEAD -- <gone>` empty
        # FOREVER — without this floor a typo'd path keeps a card eternally
        # fresh (№8, the permanent-freshness hole).
        gone = next((p for p in card.scope.paths if not (repo_root / p).exists()), None)
        if gone is not None:
            stale.append(StaleEntry(card=card, reason=f"path gone: {gone}"))
        elif _is_stale(repo_root, card.scope):
            stale.append(
                StaleEntry(card=card, reason=f"changed since {card.scope.sha}")
            )
        else:
            fresh.append(card)
    return FreshnessReport(
        stale=tuple(stale), fresh=tuple(fresh), unstamped=tuple(unstamped)
    )


def main(argv: list[str] | None = None) -> int:
    """CLI: card freshness report; ``--check`` reds on any stale card."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    parser.add_argument("--skill-dir", type=Path, default=_SKILL_DIR)
    parser.add_argument(
        "--check",
        action="store_true",
        help="exit non-zero when any card is stale (check.sh step 7c)",
    )
    args = parser.parse_args(argv)
    report = check_freshness(args.root, args.skill_dir)
    if not (report.stale or report.fresh or report.unstamped):
        print(
            "cards freshness: WARNING — 0 cards parsed (parser or skill-dir breakage?)"
        )
    print(f"STALE (restamp after re-reading): {len(report.stale)}")
    for entry in report.stale:
        print(f"  {entry.card.key} — {entry.reason}")
    for title, cards in (
        ("fresh", report.fresh),
        ("unstamped (no back wall)", report.unstamped),
    ):
        print(f"{title}: {len(cards)}")
        for card in cards:
            print(f"  {card.key}")
    print(
        f"cards freshness: {len(report.stale)} stale · {len(report.fresh)} fresh"
        f" · {len(report.unstamped)} unstamped"
    )
    if args.check and report.stale:
        print(
            "dry gate: RED — stale card(s): re-read each one against its scope"
            " paths, then restamp `**Card scope:** … · verified <short-sha>`"
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
