"""KPI counters: bump, record, summary line (dry-3 row 4 / review m19)."""

import json
from pathlib import Path

import pytest

from tooling.dry.probe.kpi import bump_runs, record, summary_line

_ZERO = {"schema": 1, "runs": 0, "hits": 0, "misses": 0, "last_miss": None}


def _kpi(tmp_path: Path) -> Path:
    p = tmp_path / "kpi.json"
    p.write_text(json.dumps(_ZERO))
    return p


def test_bump_and_summary_roundtrip(tmp_path: Path) -> None:
    p = _kpi(tmp_path)
    bump_runs(p)
    record(p, "hit", miss_date=None)
    record(p, "miss", miss_date="2026-07-11")
    assert summary_line(p) == (
        "probe runs 1 · hits 1 · misses 1 · last miss 2026-07-11"
    )


def test_summary_shows_never_before_first_miss(tmp_path: Path) -> None:
    assert summary_line(_kpi(tmp_path)).endswith("last miss never")


def test_record_rejects_unknown_outcome(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        record(_kpi(tmp_path), "maybe", miss_date=None)  # type: ignore[arg-type]


def test_load_rejects_unknown_schema(tmp_path: Path) -> None:
    p = tmp_path / "kpi.json"
    p.write_text(json.dumps({**_ZERO, "schema": 2}))
    with pytest.raises(ValueError, match="schema"):
        summary_line(p)
