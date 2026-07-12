"""tooling/dry/common helpers: repo root, tree walk, generated compare (№16)."""

import subprocess
from pathlib import Path

import pytest

from tooling.dry.common.generated import (
    check_generated,
    comparable_lines,
    generated_line,
)
from tooling.dry.common.paths import (
    REPO_ROOT,
    module_for_path,
    path_for_module,
    python_files,
)
from tooling.dry.common.ratchet import (
    load_json_baseline,
    refuse_existing_snapshot,
)


def test_repo_root_is_the_actual_repo() -> None:
    assert (REPO_ROOT / "tooling/dry/check.sh").exists()


def test_python_files_walks_and_excludes_pycache(tmp_path: Path) -> None:
    (tmp_path / "apps/x/__pycache__").mkdir(parents=True)
    (tmp_path / "apps/x/a.py").write_text("", encoding="utf-8")
    (tmp_path / "apps/x/__pycache__/a.cpython-313.pyc").write_text("", encoding="utf-8")
    files = python_files(tmp_path)
    assert [f.name for f in files] == ["a.py"]


def test_module_path_roundtrip() -> None:
    assert module_for_path("apps/x/y.py") == "apps.x.y"
    assert path_for_module("apps.x.y") == "apps/x/y.py"


def test_load_json_baseline_rejects_wrong_schema(tmp_path: Path) -> None:
    p = tmp_path / "b.json"
    p.write_text('{"schema": 99}', encoding="utf-8")
    with pytest.raises(ValueError, match="schema"):
        load_json_baseline(p, schema=1)


def test_refuse_existing_snapshot_message(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    p = tmp_path / "b.json"
    assert refuse_existing_snapshot(p, "symbols ratchet") is False
    p.write_text("{}", encoding="utf-8")
    assert refuse_existing_snapshot(p, "symbols ratchet") is True
    out = capsys.readouterr().out
    assert "rebaseline is an owner-reviewed commit: delete the file first" in out


def test_run_git_returns_stdout_or_none(tmp_path: Path) -> None:
    from tooling.dry.common.git import run_git

    assert run_git(tmp_path, "rev-parse", "HEAD") is None  # not a repo
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    assert run_git(tmp_path, "rev-parse", "--is-inside-work-tree") == "true\n"


def test_check_generated_ignores_volatile_line_only() -> None:
    fresh = "# t\n<!-- generated: aaa -->\nbody\n"
    assert comparable_lines(fresh) == ["# t", "body"]
    assert check_generated(fresh, "# t\n<!-- generated: bbb -->\nbody\n")
    assert not check_generated(fresh, "# t\n<!-- generated: aaa -->\nEDITED\n")
    assert generated_line("abc1234") == "<!-- generated: abc1234 -->"
