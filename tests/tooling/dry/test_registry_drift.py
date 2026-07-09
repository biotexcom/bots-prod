"""The four registry drift-locks (dry-1 T9, design §4.4)."""

from pathlib import Path

from tooling.dry.registry.cards import parse_cards
from tooling.dry.registry.config import (
    COUNTED_TOP_LEVEL,
    EXCLUDED_ROOT_MODULES,
    EXCLUDED_TOP_LEVEL,
    MISSING_CARD_ALLOWLIST,
    public_libs_modules,
)

_ROOT = Path(__file__).resolve().parents[3]
_SKILL_DIR = _ROOT / ".claude/skills/dry"
_REGISTRY = _ROOT / "docs/system/dry-registry.md"


def _dotted_to_path(key: str) -> Path:
    return _ROOT / (key.replace(".", "/") + ".py")


def test_lock1_cards_cite_real_modules() -> None:
    for card in parse_cards(_SKILL_DIR):
        assert (_ROOT / card.path).exists(), f"card path gone: {card.key}"
        assert _dotted_to_path(card.key) == (_ROOT / card.path), (
            f"card key ≠ its path (orphan/renamed component): {card.key}"
        )


def test_lock2_every_public_libs_module_has_card_or_allowlisted() -> None:
    carded = {c.key for c in parse_cards(_SKILL_DIR)}
    missing = set(public_libs_modules(_ROOT)) - carded - MISSING_CARD_ALLOWLIST
    assert not missing, f"public libs modules need a dry card: {sorted(missing)}"


def test_lock2_allowlist_is_shrink_only_no_stale() -> None:
    carded = {c.key for c in parse_cards(_SKILL_DIR)}
    stale = MISSING_CARD_ALLOWLIST & carded
    assert not stale, f"carded — remove from allowlist: {sorted(stale)}"


def test_lock3_registry_structural() -> None:
    text = _REGISTRY.read_text()
    assert "DO NOT EDIT BY HAND" in text.splitlines()[1]
    paths = [
        line.split("|")[2].strip().strip("`")
        for line in text.splitlines()
        if line.startswith("| `")
    ]
    assert paths, "registry table is empty"
    for p in paths:
        assert (_ROOT / p).exists(), f"registry cites a gone path: {p}"


def test_lock4_every_top_level_is_counted_or_excluded() -> None:
    seen: set[str] = set()
    for entry in _ROOT.iterdir():
        if entry.name.startswith(".") or entry.name == "__pycache__":
            continue
        if entry.is_dir() and any(entry.rglob("*.py")):
            seen.add(entry.name)
        elif entry.suffix == ".py":
            seen.add(entry.stem)
    known = COUNTED_TOP_LEVEL | set(EXCLUDED_TOP_LEVEL) | EXCLUDED_ROOT_MODULES
    unknown = seen - known
    assert not unknown, f"unregistered top-level Python homes: {sorted(unknown)}"
