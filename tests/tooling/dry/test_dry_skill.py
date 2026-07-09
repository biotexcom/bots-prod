"""dry-skill locks: ≤500 lines + the 3 pilot cards parse (dry-1 T11)."""

from pathlib import Path

from tooling.dry.registry.cards import parse_cards

_SKILL_DIR = Path(__file__).resolve().parents[3] / ".claude/skills/dry"

_PILOTS = {
    "apps.lab.features.board.card_ops",
    "apps.lab.services.board_service",
    "libs.telegram.group_sender",
}


def test_skill_md_under_500_lines() -> None:
    lines = (_SKILL_DIR / "SKILL.md").read_text().splitlines()
    assert len(lines) <= 500, "split cards into per-zone files (concept part 2, LOCKED)"


def test_three_pilot_cards_present() -> None:
    keys = {c.key for c in parse_cards(_SKILL_DIR)}
    assert keys >= _PILOTS
