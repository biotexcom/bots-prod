"""Clusters: pairs→families composition, area filter, version pin (dry-3 row 5)."""

from pathlib import Path

from tooling.dry.jscpd.gate import _Pair
from tooling.dry.probe.clusters import families, jscpd_version

_ROOT = Path(__file__).resolve().parents[3]


def _pair(a: str, b: str) -> _Pair:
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


def test_jscpd_version_reads_the_real_pin() -> None:  # single-pin drift-lock (§4.4)
    assert jscpd_version(_ROOT / "tooling/dry/check.sh") == "5.0.12"
