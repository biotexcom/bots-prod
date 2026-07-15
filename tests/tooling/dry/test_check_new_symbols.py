"""W4 ratchet: baseline, hatches, prune, string-literal trap (dry-3 row 3)."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from tooling.dry.symbols.check_new_symbols import (
    _DEFECT_PROSE,
    BaselineFile,
    Defect,
    load_baseline,
    main,
    prune_dead_hatches,
    violations,
)

_PKG = "apps/demo/services"


def _tree(tmp_path: Path, body: str) -> Path:
    f = tmp_path / _PKG / "svc.py"
    f.parent.mkdir(parents=True)
    for init in ("apps/__init__.py", "apps/demo/__init__.py", f"{_PKG}/__init__.py"):
        (tmp_path / init).write_text("")
    f.write_text(body)
    return tmp_path


def test_new_undocumented_symbol_is_red(tmp_path: Path) -> None:
    tree = _tree(tmp_path, "def fresh_helper(x: int) -> int:\n    return x\n")
    out = violations(tree, baseline=frozenset())
    assert len(out) == 1
    assert out[0].defect is Defect.MISSING_DOCSTRING
    assert out[0].symbol.qualname == "fresh_helper"


def test_documented_symbol_is_green(tmp_path: Path) -> None:
    tree = _tree(
        tmp_path,
        'def fresh_helper(x: int) -> int:\n    """Doubles x for demo."""\n'
        "    return x\n",
    )
    assert violations(tree, baseline=frozenset()) == ()


def test_baseline_symbol_is_green(tmp_path: Path) -> None:
    tree = _tree(tmp_path, "def old_helper(x: int) -> int:\n    return x\n")
    baseline = frozenset({f"{_PKG}/svc.py::old_helper"})
    assert violations(tree, baseline=baseline) == ()


def test_bare_hatch_is_flagged_as_bare(tmp_path: Path) -> None:
    body = "def a(x: int) -> int:  # dry: skip\n    return x\n"
    out = violations(_tree(tmp_path, body), baseline=frozenset())
    assert [v.defect for v in out] == [Defect.BARE_HATCH]


def test_short_reason_is_flagged_as_stub(tmp_path: Path) -> None:
    # every old _STUB_REASONS word is < 20 chars — the length floor subsumes
    # the deleted stub-word list; "todo" pins that class.
    body = "def b(x: int) -> int:  # dry: skip -- todo\n    return x\n"
    out = violations(_tree(tmp_path, body), baseline=frozenset())
    assert [v.defect for v in out] == [Defect.STUB_REASON]


def test_reasoned_hatch_is_green(tmp_path: Path) -> None:
    body = (
        "def gen(x: int) -> int:"
        "  # dry: skip -- generated stub, docs live in the proto file\n"
        "    return x\n"
    )
    assert violations(_tree(tmp_path, body), baseline=frozenset()) == ()


def test_load_baseline_returns_typed_file(tmp_path: Path) -> None:
    p = tmp_path / "b.json"
    p.write_text(
        json.dumps(
            {
                "schema": 1,
                "undocumented": ["apps/x/y.py::f"],
                "meta": {"hatches_previous": 3},
            }
        )
    )
    assert load_baseline(p) == BaselineFile(
        ids=frozenset({"apps/x/y.py::f"}), hatches_previous=3
    )


def test_load_baseline_rejects_unknown_schema(tmp_path: Path) -> None:
    p = tmp_path / "b.json"
    p.write_text(json.dumps({"schema": 2, "undocumented": [], "meta": {}}))
    with pytest.raises(ValueError, match="schema"):
        load_baseline(p)


def test_load_baseline_rejects_non_list_undocumented(tmp_path: Path) -> None:
    # Without the floor, frozenset("apps/x.py::f") would silently explode a
    # string into characters — a corrupt baseline must fail LOUD at the boundary.
    p = tmp_path / "b.json"
    p.write_text(json.dumps({"schema": 1, "undocumented": "apps/x.py::f"}))
    with pytest.raises(ValueError, match="undocumented"):
        load_baseline(p)


def test_load_baseline_rejects_non_string_ids(tmp_path: Path) -> None:
    p = tmp_path / "b.json"
    p.write_text(json.dumps({"schema": 1, "undocumented": ["apps/x.py::f", 7]}))
    with pytest.raises(ValueError, match="undocumented"):
        load_baseline(p)


def test_load_baseline_rejects_non_dict_meta(tmp_path: Path) -> None:
    p = tmp_path / "b.json"
    p.write_text(json.dumps({"schema": 1, "undocumented": [], "meta": [3]}))
    with pytest.raises(ValueError, match="meta"):
        load_baseline(p)


def test_header_spans_prints_note_on_syntax_error_skip(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # A file ast.parse cannot read is skipped — but never SILENTLY: the skip
    # prints a note so an ignored file is visible in the gate output.
    from tooling.dry.symbols.check_new_symbols import _header_spans

    (tmp_path / "broken.py").write_text("def broken(:\n")
    (tmp_path / "fine.py").write_text("def fine(x: int) -> int:\n    return x\n")
    spans = _header_spans(tmp_path, ["broken.py", "fine.py"])
    out = capsys.readouterr().out
    assert ("fine.py", 1) in spans  # the healthy file still parses
    assert "broken.py" in out
    assert "syntax error" in out


def test_hatch_inside_string_literal_is_not_a_hatch(tmp_path: Path) -> None:
    body = (
        "def f(x: int) -> int:\n"
        '    s = "# dry: skip -- inside a string literal, not a comment"\n'
        "    return len(s) + x\n"
    )
    out = violations(_tree(tmp_path, body), baseline=frozenset())
    assert len(out) == 1  # still red — the "hatch" is data, not a comment
    assert out[0].defect is Defect.MISSING_DOCSTRING


def test_prune_removes_dead_hatch_keeps_live_and_strings(tmp_path: Path) -> None:
    body = (
        "def done(x: int) -> int:  # dry: skip -- was undocumented, now it is not\n"
        '    """Documented now — the hatch above is dead."""\n'
        "    return x\n\n\n"
        "def alive(x: int) -> int:  # dry: skip -- deliberate: internal scratch API\n"
        "    return x\n\n\n"
        "def keeper(x: int) -> int:\n"
        '    """Keeps a literal."""\n'
        '    return len("# dry: skip -- in a string, never pruned") + x\n'
    )
    tree = _tree(tmp_path, body)
    pruned = prune_dead_hatches(tree)
    text = (tree / _PKG / "svc.py").read_text()
    assert len(pruned) == 1
    assert "was undocumented" not in text
    assert "deliberate: internal scratch API" in text
    assert "in a string, never pruned" in text


def test_check_reds_on_a_dead_hatch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:

    # `legacy` keeps the undocumented count nonzero so the blind-scan floor
    # stays silent; its id IS the baseline entry, so only the dead hatch reds.
    body = (
        "def done(x: int) -> int:  # dry: skip -- was undocumented, now it is not\n"
        '    """Documented now — the hatch above is dead."""\n'
        "    return x\n\n\n"
        "def legacy(x: int) -> int:\n"
        "    return x\n"
    )
    tree = _tree(tmp_path, body)
    baseline = tmp_path / "b.json"
    baseline.write_text(
        json.dumps(
            {
                "schema": 1,
                "undocumented": [f"{_PKG}/svc.py::legacy"],
                "meta": {"hatches_previous": 0},
            }
        ),
        encoding="utf-8",
    )
    rc = main(["--check", "--root", str(tree), "--baseline", str(baseline)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "dead hatch" in out
    assert "--prune" in out


def test_shrink_heals_and_never_grows(tmp_path: Path) -> None:

    body = (
        'def healed(x: int) -> int:\n    """Now documented."""\n    return x\n\n\n'
        "def legacy(x: int) -> int:\n    return x\n"
    )
    tree = _tree(tmp_path, body)
    baseline = tmp_path / "b.json"
    ids = [f"{_PKG}/svc.py::healed", f"{_PKG}/svc.py::legacy", "bogus/hand.py::x"]
    baseline.write_text(
        json.dumps({"schema": 1, "undocumented": ids, "meta": {"hatches_previous": 0}}),
        encoding="utf-8",
    )
    assert main(["--shrink", "--root", str(tree), "--baseline", str(baseline)]) == 0
    kept = json.loads(baseline.read_text(encoding="utf-8"))["undocumented"]
    assert kept == [f"{_PKG}/svc.py::legacy"]


def test_snapshot_refuses_overwrite(tmp_path: Path) -> None:

    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"schema": 1, "undocumented": [], "meta": {}}))
    tree = _tree(tmp_path, "X = 1\n")
    rc = main(["--snapshot", "--root", str(tree), "--baseline", str(baseline)])
    assert rc == 1


# --- the hatch must work where symbols actually live: on decorated / multi-line defs.
# griffe records a decorated symbol at its FIRST DECORATOR line, but the only place a
# trailing comment can sit is the `def` line — so the hatch has to be accepted anywhere
# in the header (decorators + signature), not just on griffe's line.
_REASON = "generated shim, documented in the proto"


def test_hatch_on_a_decorated_def_is_honoured(tmp_path: Path) -> None:
    body = (
        "import functools\n\n\n"
        "@functools.cache\n"
        f"def gen(x: int) -> int:  # dry: skip -- {_REASON}\n"
        "    return x\n"
    )
    assert violations(_tree(tmp_path, body), baseline=frozenset()) == ()


def test_hatch_on_a_multiline_signature_is_honoured(tmp_path: Path) -> None:
    body = (
        f"def wide(\n    x: int,\n) -> int:  # dry: skip -- {_REASON}\n    return x\n"
    )
    assert violations(_tree(tmp_path, body), baseline=frozenset()) == ()


# --- blind-scan floors: a scan that sees nothing must NEVER be read as "all healed".
# jscpd's gate reds on 0 pairs vs a non-empty baseline; the symbols ratchet needs the
# same wall, or one broken walk wipes all legacy ids / prunes every hatch — greenly.


def _nonempty_baseline(tmp_path: Path) -> Path:
    baseline = tmp_path / "b.json"
    baseline.write_text(
        json.dumps({"schema": 1, "undocumented": ["apps/x/y.py::f"], "meta": {}})
    )
    return baseline


def test_shrink_refuses_a_blind_scan(tmp_path: Path) -> None:

    (tmp_path / "apps").mkdir()  # scan roots exist, the walk just sees nothing
    baseline = _nonempty_baseline(tmp_path)
    rc = main(["--shrink", "--root", str(tmp_path), "--baseline", str(baseline)])
    assert rc == 1
    assert json.loads(baseline.read_text())["undocumented"] == ["apps/x/y.py::f"]


def test_check_refuses_a_blind_scan(tmp_path: Path) -> None:

    (tmp_path / "apps").mkdir()
    baseline = _nonempty_baseline(tmp_path)
    rc = main(["--check", "--root", str(tmp_path), "--baseline", str(baseline)])
    assert rc == 1


def test_prune_refuses_a_blind_scan(tmp_path: Path) -> None:

    (tmp_path / "apps").mkdir()
    rc = main(["--prune", "--root", str(tmp_path)])
    assert rc == 1


def test_hatch_scan_survives_c_locale(tmp_path: Path) -> None:
    # PEP 538 coercion masks the C locale unless explicitly disabled — proven
    # at Plan 2026-07-12: with these four vars, plain read_text() raises
    # UnicodeDecodeError (preferred encoding ANSI_X3.4-1968).
    body = (
        "def f(x: int) -> int:"
        "  # dry: skip -- причина по-русски достаточной длины для флора\n"
        "    return x\n"
    )
    tree = _tree(tmp_path, body)
    env = os.environ | {
        "LC_ALL": "C",
        "LANG": "C",
        "PYTHONCOERCECLOCALE": "0",
        "PYTHONUTF8": "0",
    }
    code = (
        "from pathlib import Path\n"
        "from tooling.dry.symbols.check_new_symbols import violations\n"
        f"print(len(violations(Path({str(tree)!r}), baseline=frozenset())))\n"
    )
    proc = subprocess.run(
        ["uv", "run", "python", "-c", code],
        env=env,
        cwd=Path(__file__).resolve().parents[3],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip().splitlines()[-1] == "0"  # valid RU-reason hatch


def test_prune_keeps_a_live_hatch_on_a_decorated_def(tmp_path: Path) -> None:
    # The gate REWRITES source files. Pruning a hatch that is still suppressing a
    # symbol silently deletes the developer's comment AND leaves the gate red.
    body = (
        "import functools\n\n\n"
        "@functools.cache\n"
        f"def gen(x: int) -> int:  # dry: skip -- {_REASON}\n"
        "    return x\n"
    )
    tree = _tree(tmp_path, body)
    pruned = prune_dead_hatches(tree)
    assert pruned == []
    assert _REASON in (tree / _PKG / "svc.py").read_text()


def test_every_defect_member_has_prose() -> None:
    # render_violation does _DEFECT_PROSE[defect] — a new Defect member
    # without a prose row would be a runtime KeyError, invisible to mypy.
    assert set(_DEFECT_PROSE) == set(Defect)


def test_check_clean_tree_is_ok_rc_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # The gate's happy path: documented symbol + baselined legacy → rc 0.
    # An inverted verdict here would permanently red (or green) check.sh.
    body = (
        "def fresh(x: int) -> int:\n"
        '    """Documented from birth."""\n'
        "    return x\n\n\n"
        "def legacy(x: int) -> int:\n"
        "    return x\n"
    )
    tree = _tree(tmp_path, body)
    baseline = tmp_path / "b.json"
    baseline.write_text(
        json.dumps(
            {
                "schema": 1,
                "undocumented": [f"{_PKG}/svc.py::legacy"],
                "meta": {"hatches_previous": 0},
            }
        ),
        encoding="utf-8",
    )
    rc = main(["--check", "--root", str(tree), "--baseline", str(baseline)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "symbols ratchet: OK (0 new undocumented)" in out
