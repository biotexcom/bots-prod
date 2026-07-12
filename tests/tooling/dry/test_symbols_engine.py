"""Engine units on a fixture tree + a live-repo drift-lock (dry-3 Task 1)."""

from pathlib import Path

import pytest

from tests.tooling.dry.symbols_fixtures import make_tree
from tooling.dry.symbols.engine import (
    SymbolKind,
    collect_symbols,
    symbol_id,
)


def test_collect_raises_when_no_scan_root_exists(tmp_path: Path) -> None:
    # A tree with NEITHER apps/ nor libs/ is a broken walk (renamed roots, wrong
    # --root), never "an empty repo" — returning [] here is what let one blind
    # run heal the whole W4 baseline.
    with pytest.raises(RuntimeError):
        collect_symbols(tmp_path)


def test_scope_filter_and_kinds(tmp_path: Path) -> None:
    ids = {symbol_id(s): s for s in collect_symbols(make_tree(tmp_path))}
    svc = ids["apps/demo/services/thing_service.py::ThingService"]
    assert svc.kind is SymbolKind.SERVICE_CLASS
    method = ids["apps/demo/services/thing_service.py::ThingService.build_report"]
    assert method.kind is SymbolKind.METHOD
    assert method.docstring_first_line == "Builds the daily report."
    assert method.signature == "build_report(day) -> str"
    const = ids["apps/demo/services/thing_service.py::MAX_THINGS"]
    assert const.kind is SymbolKind.CONST
    assert const.value == "5"
    undocumented = ids["apps/demo/services/thing_service.py::build_thing"]
    assert undocumented.docstring_first_line is None  # legacy row, signature-only
    # exclusions
    assert not any("providers/wiring.py" in k for k in ids)
    assert "apps/demo/handlers/entry.py::on_click" not in ids
    assert "apps/demo/handlers/entry.py::ClickCb" in ids  # classes in handlers stay
    assert not any(s.qualname == "FlowSG" for s in ids.values())
    err = ids["libs/demo/errors.py::ThingError"]
    assert err.kind is SymbolKind.ERROR
    assert err.package == "libs"
    assert svc.package == "demo"


def test_private_symbols_excluded(tmp_path: Path) -> None:
    symbols = collect_symbols(make_tree(tmp_path))
    assert not any(s.qualname.split(".")[-1].startswith("_") for s in symbols)


def test_output_sorted_and_deterministic(tmp_path: Path) -> None:
    tree = make_tree(tmp_path)
    first = collect_symbols(tree)
    assert list(first) == sorted(first, key=symbol_id)
    assert first == collect_symbols(tree)


# --- live-repo drift-lock: a griffe major bump reds HERE, never silently (grill #2)


def test_live_repo_walk_scope() -> None:
    root = Path(__file__).resolve().parents[3]
    symbols = collect_symbols(root)
    assert len(symbols) > 800, "live walk collapsed — griffe drift?"
    files = {s.file for s in symbols}
    assert not any("/providers/" in f for f in files)
    assert not any(
        s.kind is SymbolKind.FUNC and "/handlers/" in s.file for s in symbols
    )
    assert {s.package for s in symbols} == {
        "libs",
        "call_bot",
        "potential",
        "lab",
        "qa",
        "ad_telegram",
    }
