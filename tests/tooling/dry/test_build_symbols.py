"""Shard generator: format, determinism, --check tooth (dry-3 rows 1-2)."""

from pathlib import Path

import pytest

from tests.tooling.dry.symbols_fixtures import make_tree
from tooling.dry.common.generated import comparable_lines
from tooling.dry.symbols.build_symbols import (
    check_shards,
    print_delta,
    render_shard,
    write_shards,
)
from tooling.dry.symbols.engine import collect_symbols


def test_render_shard_sections_and_rows(tmp_path: Path) -> None:
    symbols = [s for s in collect_symbols(make_tree(tmp_path)) if s.package == "demo"]
    text = render_shard("demo", symbols, sha="abc1234")
    assert text.splitlines()[0] == "# dry symbols — demo — GENERATED, do not edit"
    assert "<!-- generated: abc1234" in text
    assert "## build" in text
    assert "`build_report(day) -> str` — Builds the daily report." in text
    assert "## constants" in text
    assert "`MAX_THINGS = 5`" in text


def test_check_green_after_regen_red_after_hand_edit(tmp_path: Path) -> None:
    tree = make_tree(tmp_path)
    out = tree / "docs/system/dry-symbols"
    write_shards(tree, out)
    assert check_shards(tree, out) == 0
    shard = out / "demo.md"  # the shard that carries the docstring being edited
    shard.write_text(shard.read_text().replace("Builds the daily", "LIES about the"))
    assert check_shards(tree, out) == 1


def test_check_ignores_volatile_header_only_diff(tmp_path: Path) -> None:
    tree = make_tree(tmp_path)
    out = tree / "docs/system/dry-symbols"
    write_shards(tree, out)
    shard = next(out.glob("*.md"))
    bumped = shard.read_text().replace(
        shard.read_text().splitlines()[2],
        "<!-- generated: fffffff · symbols 0 · documented 0 · undocumented 0 -->",
    )
    shard.write_text(bumped)
    assert check_shards(tree, out) == 0  # volatile line excluded (C4)


def test_comparable_lines_strips_only_generated_line() -> None:
    text = "# t\n<!-- regenerate: cmd -->\n<!-- generated: x -->\nbody\n"
    assert comparable_lines(text) == ["# t", "<!-- regenerate: cmd -->", "body"]


def test_check_red_on_missing_shard(tmp_path: Path) -> None:
    tree = make_tree(tmp_path)
    out = tree / "docs/system/dry-symbols"
    write_shards(tree, out)
    next(out.glob("*.md")).unlink()
    assert check_shards(tree, out) == 1


def test_print_delta_honest_when_git_unavailable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tree = make_tree(tmp_path)          # NOT a git repo
    out = tree / "docs/system/dry-symbols"
    write_shards(tree, out)
    print_delta(tree, out)
    text = capsys.readouterr().out
    assert "delta unknown (git unavailable) — skipping" in text
    assert "new symbols since last commit" not in text


def test_committed_shards_match_code() -> None:
    _ROOT = Path(__file__).resolve().parents[3]
    rc = check_shards(_ROOT, _ROOT / "docs/system/dry-symbols")
    assert rc == 0, (
        "committed shards drifted from code — regenerate AND commit them:\n"
        "  uv run python -m tooling.dry.symbols.build_symbols"
    )


def test_check_red_on_extra_shard(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tree = make_tree(tmp_path)
    out = tree / "docs/system/dry-symbols"
    write_shards(tree, out)
    (out / "ghostpkg.md").write_text("# ghost shard\n", encoding="utf-8")
    assert check_shards(tree, out) == 1
    assert "ghostpkg: extra shard (package gone)" in capsys.readouterr().out


def test_regen_deletes_stale_shard(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tree = make_tree(tmp_path)
    out = tree / "docs/system/dry-symbols"
    write_shards(tree, out)
    (out / "ghostpkg.md").write_text("# ghost shard\n", encoding="utf-8")
    write_shards(tree, out)
    assert not (out / "ghostpkg.md").exists()
    assert "ghostpkg: shard removed (package gone)" in capsys.readouterr().out


def test_render_shard_covers_every_kind(tmp_path: Path) -> None:
    symbols = collect_symbols(make_tree(tmp_path))
    text = render_shard("demo", [s for s in symbols if s.package == "demo"], sha="x")
    assert "render_prompt" in text  # METHOD of a dataclass — the №1 class
    for section in ("## types", "## errors", "## services", "## constants"):
        assert section in text
