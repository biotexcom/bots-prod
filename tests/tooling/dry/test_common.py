"""tooling/dry/common helpers: repo root, tree walk, generated compare (№16)."""

import subprocess
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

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


_body_lines = st.lists(
    st.text(alphabet=st.characters(exclude_characters="\n\r"), max_size=40).filter(
        lambda s: not s.startswith("<!-- generated:")
    ),
    max_size=10,
)


@given(
    body=_body_lines,
    sha_a=st.text("0123456789abcdef", min_size=7, max_size=7),
    sha_b=st.text("0123456789abcdef", min_size=7, max_size=7),
)
def test_check_generated_property_same_body_any_sha_matches(
    body: list[str], sha_a: str, sha_b: str
) -> None:
    fresh = "\n".join([generated_line(sha_a), *body])
    on_disk = "\n".join([generated_line(sha_b), *body])
    assert check_generated(fresh, on_disk)  # volatile header never breaks compare
    assert not check_generated(fresh, on_disk + "\nEDITED")  # any body drift reds


def test_check_generated_ignores_volatile_line_only() -> None:
    fresh = "# t\n<!-- generated: aaa -->\nbody\n"
    assert comparable_lines(fresh) == ["# t", "body"]
    assert check_generated(fresh, "# t\n<!-- generated: bbb -->\nbody\n")
    assert not check_generated(fresh, "# t\n<!-- generated: aaa -->\nEDITED\n")
    assert generated_line("abc1234") == "<!-- generated: abc1234 -->"


def test_report_check_three_verdicts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from tooling.dry.common.generated import report_check

    target = tmp_path / "gen.md"
    fresh = "<!-- generated: aaa -->\nbody\n"
    assert report_check("demo", target, fresh) == 1  # missing
    target.write_text("<!-- generated: bbb -->\nEDITED\n", encoding="utf-8")
    assert report_check("demo", target, fresh) == 1  # drifted
    target.write_text("<!-- generated: bbb -->\nbody\n", encoding="utf-8")
    assert report_check("demo", target, fresh) == 0  # OK (volatile line ignored)
    out = capsys.readouterr().out
    assert "demo --check: RED — gen.md missing" in out.replace(str(tmp_path) + "/", "")
    assert "demo --check: RED — drifted (hand edit or stale regen)" in out
    assert "demo --check: OK" in out
