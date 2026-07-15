"""Registry generator units: one-liners, levels, candidates (dry-1 T9)."""

from pathlib import Path

import pytest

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


def test_main_check_delegates_to_report_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # --check's verdict IS report_check's verdict — main must hand it the
    # canonical output path, the "registry" label, and a fresh render, and
    # return its exit code untouched. grimp is stubbed (fixture trees are
    # unwalkable — see the note in test_registry_check_compare above).
    import tooling.dry.registry.build_registry as br

    class _FakeGraph:
        modules: frozenset[str] = frozenset()

        def find_modules_that_directly_import(self, module: str) -> set[str]:
            return set()

    seen: dict[str, object] = {}

    def _fake_report_check(name: str, output: Path, fresh: str) -> int:
        seen["name"], seen["output"], seen["fresh"] = name, output, fresh
        return 7  # sentinel — main must return it untouched

    monkeypatch.setattr(
        "tooling.dry.registry.build_registry.grimp.build_graph",
        lambda *a, **k: _FakeGraph(),
    )
    monkeypatch.setattr(br, "report_check", _fake_report_check)
    assert br.main(["--check"]) == 7
    assert seen["name"] == "registry"
    assert seen["output"] == br._OUTPUT
    assert isinstance(seen["fresh"], str)
    assert str(seen["fresh"]).startswith("# DRY registry — generated")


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
