"""Feature index: spec rows, debt counter, grouping, dates (dry-3 row 10)."""

import subprocess
from pathlib import Path

import pytest

from tooling.dry.features.build_feature_index import collect_specs, render_index


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    (repo / "docs/system/apps/potential").mkdir(parents=True)
    (repo / "docs/system/libs").mkdir(parents=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@t")
    _git(repo, "config", "user.name", "t")
    (repo / "docs/system/apps/potential/media.md").write_text(
        "# System — media intake\n\nInbound media files: mime detection.\n"
    )
    (repo / "docs/system/libs/phones.md").write_text(
        "# Contact Phones\n\n| col |\n|---|\n"
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "seed specs")
    return repo


def test_conforming_spec_row(tmp_path: Path) -> None:
    rows = collect_specs(_make_repo(tmp_path))
    media = next(r for r in rows if r.rel_path == "apps/potential/media.md")
    assert media.name == "media intake"
    assert media.description == "Inbound media files: mime detection."
    assert media.project == "potential"
    assert media.last_modified is not None
    assert media.last_modified.count("-") == 2  # committed → YYYY-MM-DD


def test_bare_h1_spec_counts_as_debt(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    rows = collect_specs(repo)
    phones = next(r for r in rows if r.rel_path == "libs/phones.md")
    assert phones.name == "Contact Phones"
    assert phones.description is None  # table-led body → debt
    text = render_index(rows, sha="abc1234")
    assert "specs without a description: 1 ⚠️" in text
    assert "⚠️ no description" in text


def test_grouped_by_project_and_links_keep_md(tmp_path: Path) -> None:
    text = render_index(collect_specs(_make_repo(tmp_path)), sha="abc1234")
    assert "## potential" in text and "## libs" in text
    assert "[media intake](apps/potential/media.md)" in text
    assert "](/" not in text  # links never lead with /


def test_zero_spec_rows_is_red_and_file_untouched(tmp_path: Path) -> None:
    from tooling.dry.features.build_feature_index import main

    (tmp_path / "docs/system").mkdir(parents=True)  # no apps/, no libs/
    out = tmp_path / "docs/system/FEATURES.md"
    out.write_text("previous content\n", encoding="utf-8")
    assert main(["--root", str(tmp_path)]) == 1
    assert out.read_text(encoding="utf-8") == "previous content\n"


def test_check_mode_red_on_hand_edit_green_after_regen(tmp_path: Path) -> None:
    from tooling.dry.features.build_feature_index import main

    repo = _make_repo(tmp_path)
    assert main(["--root", str(repo)]) == 0  # regen writes the index
    assert main(["--root", str(repo), "--check"]) == 0
    out = repo / "docs/system/FEATURES.md"
    out.write_text(
        out.read_text(encoding="utf-8").replace("media intake", "EDITED"),
        encoding="utf-8",
    )
    assert main(["--root", str(repo), "--check"]) == 1
    assert "EDITED" in out.read_text(encoding="utf-8")  # check never writes


def test_untracked_spec_renders_dash_date(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    (repo / "docs/system/libs/fresh.md").write_text(
        "# System — fresh thing\n\nNot committed yet.\n"
    )
    rows = collect_specs(repo)
    fresh = next(r for r in rows if r.rel_path == "libs/fresh.md")
    assert fresh.last_modified is None  # C12: never the wall clock
    text = render_index(rows, sha="abc1234")
    assert "| [fresh thing](libs/fresh.md) | Not committed yet. | — |" in text


def test_git_unavailable_prints_warning_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Whole-run git failure must be announced (common/git contract) — without
    # it a placeholder-filled FEATURES.md reads like a real measurement.
    from tooling.dry.features.build_feature_index import main

    tree = tmp_path / "not-a-repo"
    (tree / "docs/system/apps/potential").mkdir(parents=True)
    (tree / "docs/system/apps/potential/media.md").write_text(
        "# System — media intake\n\nInbound media files.\n"
    )
    rc = main(["--root", str(tree)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "WARNING — git unavailable" in out
    assert "<!-- generated: 0000000 -->" in (
        tree / "docs/system/FEATURES.md"
    ).read_text(encoding="utf-8")
