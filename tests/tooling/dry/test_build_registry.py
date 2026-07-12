"""Registry generator units: one-liners, levels, candidates (dry-1 T9)."""

from pathlib import Path

from tooling.dry.registry.build_registry import (
    LadderLevel,
    demote_candidates,
    level_for,
    one_liner,
)
from tooling.dry.registry.cards import parse_cards


def test_one_liner_first_docstring_line(tmp_path: Path) -> None:
    f = tmp_path / "m.py"
    f.write_text('"""First line.\n\nRest."""\nX = 1\n')
    assert one_liner(f) == "First line."


def test_one_liner_missing_docstring(tmp_path: Path) -> None:
    f = tmp_path / "m.py"
    f.write_text("X = 1\n")
    assert one_liner(f) == "(no docstring)"


def test_level_for() -> None:
    assert level_for("libs.telegram.group_sender") is LadderLevel.LIBS
    assert level_for("apps.potential.common.helpers") is LadderLevel.COMMON
    assert level_for("apps.lab.features.board.card_ops") is LadderLevel.FEATURE


def test_demote_only_when_single_project_and_libs() -> None:
    rows = {
        "libs.a": {"apps.lab"},  # candidate
        "libs.b": {"apps.lab", "apps.potential"},
        "libs.c": {"apps.lab", "libs"},  # libs-internal consumer blocks
        "apps.lab.common.x": {"apps.lab"},  # not libs level
    }
    assert demote_candidates(rows) == ("libs.a",)


def test_registry_check_compare_is_volatile_line_free() -> None:
    # grimp cannot walk fixture trees (importable real packages only) — the
    # --check determinism compare is this pure function + the check.sh wiring.
    from tooling.dry.common.generated import check_generated

    a = "# DRY registry — generated\n| `k` | `p` | d | 1 | libs | libs |\n"
    assert check_generated(a, a)
    assert not check_generated(a, a.replace("| 1 |", "| 2 |"))


def test_parse_cards_roundtrip(tmp_path: Path) -> None:
    (tmp_path / "SKILL.md").write_text(
        "---\nname: dry\n---\n\n### apps.lab.features.board.card_ops\n"
        "`apps/lab/features/board/card_ops.py`\n- **Use when:** repainting a card\n"
    )
    cards = parse_cards(tmp_path)
    assert cards[0].key == "apps.lab.features.board.card_ops"
    assert cards[0].path == "apps/lab/features/board/card_ops.py"
