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


_SHARD_LINE_CAP = 300


def test_card_shards_under_line_cap() -> None:
    """A shard past the cap must be split into sub-zone shards by package."""
    for shard in sorted(_SKILL_DIR.glob("cards-*.md")):
        lines = len(shard.read_text().splitlines())
        assert lines <= _SHARD_LINE_CAP, (
            f"{shard.name} is {lines} lines (cap {_SHARD_LINE_CAP}) — split the fat"
            " sub-zone out by package (cards-<zone>-<subpackage>.md, e.g."
            " cards-libs-llm.md): move the cards verbatim, give the new shard an H1"
            " + '## Contents', and add its link line to SKILL.md §4"
        )


def test_every_card_shard_linked_from_skill_md() -> None:
    """Every shard is navigable — SKILL.md must mention each cards-*.md by name."""
    skill_text = (_SKILL_DIR / "SKILL.md").read_text()
    for shard in sorted(_SKILL_DIR.glob("cards-*.md")):
        assert shard.name in skill_text, (
            f"{shard.name} exists but SKILL.md never mentions it — add its link"
            " line to §4 so readers can navigate to it (one level deep)"
        )


def test_card_shards_carry_contents_listing_every_key() -> None:
    """Every cards-*.md shard opens with a Contents list naming each card key."""
    shards = sorted(_SKILL_DIR.glob("cards-*.md"))
    assert shards, "no card shards found beside the dry SKILL.md"
    cards = parse_cards(_SKILL_DIR)
    for shard in shards:
        head = shard.read_text().split("### ", 1)[0]
        assert "## Contents" in head, f"{shard.name}: no '## Contents' section"
        for key in (c.key for c in cards if c.file == shard.name):
            assert f"`{key}`" in head, f"{shard.name}: `{key}` missing from Contents"
