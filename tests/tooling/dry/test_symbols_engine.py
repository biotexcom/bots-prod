"""Engine units on a fixture tree + a live-repo drift-lock (dry-3 Task 1)."""

from pathlib import Path

from tooling.dry.symbols.engine import (
    SymbolKind,
    collect_symbols,
    symbol_id,
)

_FIXTURE_FILES = {
    "apps/demo/services/thing_service.py": '''
"""Service module."""


class ThingService:
    """Orchestrates things."""

    def build_report(self, day: str) -> str:
        """Builds the daily report."""
        return day

    def _private(self) -> None: ...


def build_thing(kind: str) -> str:
    return kind


MAX_THINGS = 5
''',
    "apps/demo/handlers/entry.py": '''
"""Handlers module."""


def on_click(payload: str) -> None:
    """Module-level handler — must be excluded (handlers FUNC rule)."""


class ClickCb:
    """Not a CallbackData subclass — stays (service class)."""
''',
    "apps/demo/providers/wiring.py": '''
"""Provider module — everything here is excluded (providers rule)."""


def provide_thing() -> int:
    """Wiring."""
    return 1
''',
    "apps/demo/states.py": '''
"""Flow states."""

from aiogram.fsm.state import State, StatesGroup


class FlowSG(StatesGroup):
    waiting = State()
''',
    "libs/demo/errors.py": '''
"""Errors."""


class ThingError(Exception):
    """Raised when the thing breaks."""
''',
}


def _make_tree(tmp_path: Path) -> Path:
    for rel, body in _FIXTURE_FILES.items():
        f = tmp_path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(body)
    for pkg_init in (
        "apps/__init__.py",
        "apps/demo/__init__.py",
        "apps/demo/services/__init__.py",
        "apps/demo/handlers/__init__.py",
        "apps/demo/providers/__init__.py",
        "libs/__init__.py",
        "libs/demo/__init__.py",
    ):
        (tmp_path / pkg_init).write_text("")
    return tmp_path


def test_scope_filter_and_kinds(tmp_path: Path) -> None:
    ids = {symbol_id(s): s for s in collect_symbols(_make_tree(tmp_path))}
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
    symbols = collect_symbols(_make_tree(tmp_path))
    assert not any(s.qualname.split(".")[-1].startswith("_") for s in symbols)


def test_output_sorted_and_deterministic(tmp_path: Path) -> None:
    tree = _make_tree(tmp_path)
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
        "libs", "call_bot", "potential", "lab", "qa", "ad_telegram",
    }
