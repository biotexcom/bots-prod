"""4-source probe: find, rank, truncation honesty, CLI smoke (dry-3 row 4)."""

import re
from pathlib import Path

import pytest

from tooling.dry.probe.reuse_probe import main, rank
from tooling.dry.probe.sources import Candidate, ProbeSource
from tooling.dry.probe.sources import features as features_source
from tooling.dry.probe.sources import live_code as live_code_source
from tooling.dry.probe.sources import registry as registry_source
from tooling.dry.probe.sources import symbols as symbols_source

_GLOSSARY_WITH_MIME = """\
## Naming is the search key

| concept | canonical term | synonyms | RU query aliases |
|---|---|---|---|
| map value→value | `<x>_for_<y>` | mime, lookup | маппинг, соответствие |
"""


def _tree(tmp_path: Path) -> Path:
    media = tmp_path / "libs/demo/media.py"
    media.parent.mkdir(parents=True)
    for init in ("libs/__init__.py", "libs/demo/__init__.py"):
        (tmp_path / init).write_text("")
    media.write_text(
        "def mime_for_kind(kind: str) -> str:\n"
        '    """Maps a media kind to its mime type."""\n'
        "    return kind\n"
    )
    spec = tmp_path / "docs/system/apps/potential/media.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("# System — media intake\n\nInbound media files: mime detection.\n")
    return tmp_path


def test_report_points_at_card_shard_for_carded_hit(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A shown hit whose module has a catalog card prints its shard pointer."""
    monkeypatch.setattr(
        "tooling.dry.probe.reuse_probe.kpi.bump_runs", lambda _path: None
    )
    main(["group sender flood", "--no-radar"])
    out = capsys.readouterr().out
    assert "== catalog cards ==" in out
    assert (
        "`libs.telegram.group_sender` → .claude/skills/dry/cards-libs-telegram.md"
        in out
    )


def test_symbols_source_finds_by_name(tmp_path: Path) -> None:
    cands = symbols_source.find(frozenset({"mime"}), _tree(tmp_path))
    match = [c for c in cands if c.key == "mime_for_kind"]
    assert match and match[0].source is ProbeSource.SYMBOLS


def test_probe_expands_query_via_glossary(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A RU query only matches after glossary expansion — proves expand() runs."""
    tree = _tree(tmp_path)
    glossary = tmp_path / "glossary.md"
    glossary.write_text(_GLOSSARY_WITH_MIME)
    rc = main(
        [
            "маппинг",
            "--top",
            "3",
            "--root",
            str(tree),
            "--glossary",
            str(glossary),
            "--no-radar",
        ]
    )
    out = capsys.readouterr().out
    assert rc == 0
    assert "mime_for_kind" in out


def test_gibberish_query_empty_and_exit_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc = main(["zzzqqqxxx", "--root", str(_tree(tmp_path)), "--no-radar"])
    out = capsys.readouterr().out
    assert rc == 0
    # №27 pin: BOTH halves render their header and their own empty verdict
    assert "== similar symbols ==" in out
    assert "== similar FEATURES ==" in out
    assert out.count("nothing found") >= 2


_REGISTRY_ROW = (
    "| `libs.demo.media` | `libs/demo/media.py` | Maps kinds | 3 | libs | libs |\n"
)


def test_registry_source_finds_and_counts(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    reg = tree / "docs/system/dry-registry.md"
    reg.parent.mkdir(parents=True, exist_ok=True)
    reg.write_text(
        "| component | path | description | consumers | projects | level |\n"
        "|---|---|---|---|---|---|\n" + _REGISTRY_ROW,
        encoding="utf-8",
    )
    cands = registry_source.find(frozenset({"maps"}), tree)
    assert [c.key for c in cands] == ["libs.demo.media"]
    assert registry_source.consumers_by_module(tree) == {"libs.demo.media": 3}


def test_registry_source_real_file_drift_lock() -> None:
    _ROOT = Path(__file__).resolve().parents[3]
    consumers = registry_source.consumers_by_module(_ROOT)
    assert "libs.core.timezone" in consumers  # 119-row registry parses


def test_live_code_caps_at_50_and_dedupes(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    blob = "\n".join(f"mime_line_{i} = {i}" for i in range(80)) + "\n"
    (tree / "libs/demo/bulk.py").write_text(blob, encoding="utf-8")
    cands = live_code_source.find(frozenset({"mime"}), tree)
    assert len(cands) == 50
    assert len({(c.file, c.line) for c in cands}) == 50


def test_truncation_line_is_honest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tree = _tree(tmp_path)
    many = tmp_path / "libs/demo/many.py"
    many.write_text(
        "\n\n".join(
            f"def mime_variant_{i}(x: int) -> int:\n    return x" for i in range(10)
        )
        + "\n"
    )
    rc = main(["mime", "--top", "3", "--root", str(tree), "--no-radar"])
    out = capsys.readouterr().out
    assert rc == 0
    shown = re.search(r"showing 3 of (\d+) raw matches", out)
    assert shown is not None and int(shown.group(1)) > 3


def test_sources_line_reports_missing_registry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc = main(["mime", "--root", str(_tree(tmp_path)), "--no-radar"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "SOURCES:" in out
    assert "registry MISSING (docs/system/dry-registry.md)" in out
    assert "symbols ok" in out


def test_sources_drift_lock_every_enum_member_mapped() -> None:
    from tooling.dry.probe.reuse_probe import _SOURCES

    assert set(_SOURCES) == set(ProbeSource)


def test_sentinel_business_today_is_findable() -> None:
    # business_today is drift-locked by timezone.md's registry table — the most
    # rename-proof anchor in the repo.
    _ROOT = Path(__file__).resolve().parents[3]
    hits = symbols_source.find(frozenset({"business_today"}), _ROOT)
    assert any(c.file == "libs/core/timezone.py" for c in hits)


def test_probe_prints_recency_unavailable_outside_a_repo(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc = main(["mime", "--root", str(_tree(tmp_path)), "--no-radar"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "liveness: git recency unavailable — ranking by consumers only" in out


def test_probe_exit_zero_when_radar_unavailable(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tooling.dry.probe import clusters

    monkeypatch.setattr(
        clusters,
        "run_radar",
        lambda root: clusters.RadarResult(pairs=None, note="npx not found"),
    )
    rc = main(["mime", "--root", str(_tree(tmp_path))])  # radar NOT disabled
    out = capsys.readouterr().out
    assert rc == 0
    assert "duplicate-families radar unavailable — npx not found" in out


def test_rank_prefers_registry_consumers(tmp_path: Path) -> None:
    rich = Candidate(
        key="libs.a.fn",
        file="libs/a.py",
        line=1,
        context="",
        source=ProbeSource.SYMBOLS,
        module="libs.a",
    )
    poor = Candidate(
        key="libs.b.fn",
        file="libs/b.py",
        line=1,
        context="",
        source=ProbeSource.SYMBOLS,
        module="libs.b",
    )
    ranked = rank(
        [poor, rich],
        consumers={"libs.a": 5, "libs.b": 0},
        repo_root=tmp_path,
        top=2,
    )
    assert ranked[0] is rich


def test_features_source_matches_spec_h1(tmp_path: Path) -> None:
    cands = features_source.find(frozenset({"media"}), _tree(tmp_path))
    match = [c for c in cands if c.key == "media intake"]
    assert match and match[0].source is ProbeSource.FEATURES


def test_features_source_finds_by_description(tmp_path: Path) -> None:
    cands = features_source.find(frozenset({"mime detection"}), _tree(tmp_path))
    assert [c.key for c in cands] == ["media intake"]
    assert cands[0].context == "Inbound media files: mime detection."


def test_features_source_ignores_features_md(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    ghost = tree / "docs/system/FEATURES.md"
    ghost.write_text(
        "| [ghost row](apps/x/ghost.md) | only in the index | — |\n",
        encoding="utf-8",
    )
    assert features_source.find(frozenset({"ghost"}), tree) == []


def test_cli_smoke_two_halves(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc = main(["mime", "--top", "3", "--root", str(_tree(tmp_path)), "--no-radar"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "== similar symbols ==" in out
    assert "== similar FEATURES ==" in out
    assert "media intake" in out


def test_sources_line_reports_no_scan_roots_and_no_specs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # A bare tree (no apps/, libs/, docs/system specs) must degrade ALL
    # sources loudly — this whole mechanism exists so a broken source never
    # returns empty results indistinguishable from "nothing matched".
    (tmp_path / "empty").mkdir()
    rc = main(["mime", "--root", str(tmp_path / "empty"), "--no-radar"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "symbols no symbol scan root" in out
    assert "live_code no symbol scan root" in out
    assert "features no spec files" in out
    assert "registry MISSING" in out


def test_sources_line_reports_zero_row_registry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tree = _tree(tmp_path)
    (tree / "docs/system/dry-registry.md").write_text("# header only, no rows\n")
    rc = main(["mime", "--root", str(tree), "--no-radar"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "registry 0 rows parsed" in out
