"""Card freshness back wall — re-attestation report (dry-3 row 6, seed pin).

A stamped card (``Card scope:`` line) is STALE when any of its scope paths
changed after its verified sha (``git log <sha>..HEAD -- <paths>`` non-empty)
— the card's claims were verified against code that has since moved. Cards
without the line are "unstamped" (no back wall). Report-only, ALWAYS exit 0 —
the back wall informs restamping, never blocks (check.sh step 7c).
"""

import argparse
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from tooling.dry.registry.cards import Card, parse_cards

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SKILL_DIR = _REPO_ROOT / ".claude/skills/dry"


@dataclass(frozen=True, slots=True)
class FreshnessReport:
    """Every card, bucketed: stale / fresh / unstamped."""

    stale: tuple[Card, ...]
    fresh: tuple[Card, ...]
    unstamped: tuple[Card, ...]


def _is_stale(repo_root: Path, card: Card) -> bool:
    proc = subprocess.run(
        [
            "git",
            "-C",
            str(repo_root),
            "log",
            "--oneline",
            f"{card.verified_sha}..HEAD",
            "--",
            *card.scope_paths,
        ],
        capture_output=True,
        text=True,
    )
    # unknown sha (rebased away / fixture) also needs a restamp → stale
    return proc.returncode != 0 or bool(proc.stdout.strip())


def check_freshness(repo_root: Path, skill_dir: Path) -> FreshnessReport:
    """Bucket every card by its scope-paths change history since its stamp."""
    stale: list[Card] = []
    fresh: list[Card] = []
    unstamped: list[Card] = []
    for card in parse_cards(skill_dir):
        if card.verified_sha is None or not card.scope_paths:
            unstamped.append(card)
        elif _is_stale(repo_root, card):
            stale.append(card)
        else:
            fresh.append(card)
    return FreshnessReport(
        stale=tuple(stale), fresh=tuple(fresh), unstamped=tuple(unstamped)
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=_REPO_ROOT)
    parser.add_argument("--skill-dir", type=Path, default=_SKILL_DIR)
    args = parser.parse_args(argv)
    report = check_freshness(args.root, args.skill_dir)
    for title, cards in (
        ("STALE (restamp after re-reading)", report.stale),
        ("fresh", report.fresh),
        ("unstamped (no back wall)", report.unstamped),
    ):
        print(f"{title}: {len(cards)}")
        for card in cards:
            print(f"  {card.key}")
    print(
        f"cards freshness: {len(report.stale)} stale · {len(report.fresh)} fresh"
        f" · {len(report.unstamped)} unstamped (report-only)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
