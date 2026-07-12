"""tooling/dry/common helpers: repo root, tree walk, generated compare (№16)."""

from pathlib import Path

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


def test_check_generated_ignores_volatile_line_only() -> None:
    fresh = "# t\n<!-- generated: aaa -->\nbody\n"
    assert comparable_lines(fresh) == ["# t", "body"]
    assert check_generated(fresh, "# t\n<!-- generated: bbb -->\nbody\n")
    assert not check_generated(fresh, "# t\n<!-- generated: aaa -->\nEDITED\n")
    assert generated_line("abc1234") == "<!-- generated: abc1234 -->"
