"""Clusters: pairs→families composition, area filter, version pin (dry-3 row 5)."""

import re
from pathlib import Path

import pytest

from tooling.dry.jscpd.gate import Pair
from tooling.dry.probe.clusters import families, jscpd_version, render_report

_ROOT = Path(__file__).resolve().parents[3]


def _pair(a: str, b: str) -> Pair:
    def side(name: str) -> dict:  # type: ignore[type-arg]
        return {
            "name": name,
            "start": 1,
            "end": 9,
            "startLoc": {"line": 1, "column": 1, "position": 0},
            "endLoc": {"line": 9, "column": 1, "position": 90},
        }

    return {"firstFile": side(a), "secondFile": side(b)}  # type: ignore[typeddict-item]


def test_three_copies_one_family() -> None:
    pairs = [_pair("apps/x/a.py", "apps/x/b.py"), _pair("apps/x/b.py", "apps/y/c.py")]
    fams = families(pairs, areas=())
    assert len(fams) == 1 and len(fams[0].locations) == 3


def test_area_filter_marks_membership() -> None:
    pairs = [_pair("apps/x/a.py", "apps/x/b.py"), _pair("libs/m.py", "libs/n.py")]
    fams = families(pairs, areas=("apps/x",))
    assert sorted(f.in_area for f in fams) == [False, True]


def test_jscpd_version_pin_is_semver_shaped() -> None:
    # single-pin drift-lock (§4.4): the VALUE lives ONLY in check.sh (№28) —
    # this asserts shape, never the number, so a bump touches one file.
    assert re.fullmatch(r"\d+\.\d+\.\d+", jscpd_version(_ROOT / "tooling/dry/check.sh"))


def test_run_radar_unavailable_without_npx(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from tooling.dry.probe import clusters

    def _no_npx(*args: object, **kwargs: object) -> object:
        raise FileNotFoundError("npx")

    monkeypatch.setattr("tooling.dry.probe.clusters.subprocess.run", _no_npx)
    result = clusters.run_radar(tmp_path)
    assert result.pairs is None
    assert "npx" in (result.note or "")


class _FakeProc:
    def __init__(self, returncode: int, stderr: str) -> None:
        self.returncode = returncode
        self.stderr = stderr


def test_run_radar_degrades_when_no_report_with_stderr(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # jscpd ran but produced no report — the first stderr line becomes the note.
    from tooling.dry.probe import clusters

    def _fake_run(cmd: list[str], **kwargs: object) -> _FakeProc:
        return _FakeProc(returncode=2, stderr="ENOSPC: no space left\nmore")

    monkeypatch.setattr("tooling.dry.probe.clusters.subprocess.run", _fake_run)
    result = clusters.run_radar(tmp_path)
    assert result.pairs is None
    assert result.note == "ENOSPC: no space left"


def test_run_radar_degrades_when_no_report_and_silent_stderr(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # No report AND nothing on stderr — the note still names the exit code.
    from tooling.dry.probe import clusters

    def _fake_run(cmd: list[str], **kwargs: object) -> _FakeProc:
        return _FakeProc(returncode=3, stderr="")

    monkeypatch.setattr("tooling.dry.probe.clusters.subprocess.run", _fake_run)
    result = clusters.run_radar(tmp_path)
    assert result.pairs is None
    assert result.note == "jscpd exited 3 with no report"


def test_run_radar_degrades_on_malformed_report_json(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from tooling.dry.probe import clusters

    def _fake_run(cmd: list[str], **kwargs: object) -> _FakeProc:
        (Path(cmd[-1]) / "jscpd-report.json").write_text("{not json")
        return _FakeProc(returncode=0, stderr="")

    monkeypatch.setattr("tooling.dry.probe.clusters.subprocess.run", _fake_run)
    result = clusters.run_radar(tmp_path)
    assert result.pairs is None
    assert result.note  # the JSONDecodeError text, degradation stays exit-0


def test_run_radar_degrades_on_non_list_duplicates(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # A parseable report whose "duplicates" is not a list must degrade like any
    # other malformed report — never leak a non-list into families().
    from tooling.dry.probe import clusters

    def _fake_run(cmd: list[str], **kwargs: object) -> object:
        (Path(cmd[-1]) / "jscpd-report.json").write_text('{"duplicates": "nope"}')

        class _Proc:
            returncode = 0
            stderr = ""

        return _Proc()

    monkeypatch.setattr("tooling.dry.probe.clusters.subprocess.run", _fake_run)
    result = clusters.run_radar(tmp_path)
    assert result.pairs is None
    assert "duplicates" in (result.note or "")


def test_render_report_repo_wide_title_without_area() -> None:
    pairs = [_pair("apps/x/a.py", "apps/x/b.py")]
    fams = families(pairs, areas=())
    text = render_report(fams, areas=())
    assert text.startswith("repo-wide duplicate families: 1")
    assert "in your area" not in text
    assert all(len(f.locations) >= 2 for f in fams)
