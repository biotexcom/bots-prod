"""jscpd gate: fingerprints, union-find classes, baseline ratchet (dry-1 T7)."""

import json
from pathlib import Path

import pytest

from tooling.dry.jscpd.gate import (
    Pair,
    _accept_pairs,
    _Side,
    _side_key,
    apply_gate,
    clone_classes,
    fingerprint,
)


def _side_at(name: str, end_pos: int) -> _Side:
    return {
        "name": name,
        "start": 1,
        "end": 1,
        "startLoc": {"line": 1, "column": 1, "position": 0},
        "endLoc": {"line": 1, "column": 1, "position": end_pos},
    }


def _pair(
    f1: str,
    s1: int,
    e1: int,
    p1: tuple[int, int],
    f2: str,
    s2: int,
    e2: int,
    p2: tuple[int, int],
) -> Pair:
    def side(name: str, start: int, end: int, pos: tuple[int, int]) -> _Side:
        return {
            "name": name,
            "start": start,
            "end": end,
            "startLoc": {"line": start, "column": 1, "position": pos[0]},
            "endLoc": {"line": end, "column": 1, "position": pos[1]},
        }

    return {"firstFile": side(f1, s1, e1, p1), "secondFile": side(f2, s2, e2, p2)}


@pytest.fixture
def two_clones(tmp_path: Path) -> tuple[Path, Pair]:
    body = b"x = 1\ny = 2\nz = x + y\n"
    cyr_comment = "# комм\n".encode()  # Cyrillic → byte offset != char offset
    (tmp_path / "a.py").write_bytes(cyr_comment + body)
    (tmp_path / "b.py").write_bytes(body + b"# tail\n")
    off = len(cyr_comment)
    pair = _pair(
        str(tmp_path / "a.py"),
        2,
        4,
        (off, off + len(body)),
        str(tmp_path / "b.py"),
        1,
        3,
        (0, len(body)),
    )
    return tmp_path, pair


def test_fingerprint_is_content_addressed_and_order_free(
    two_clones: tuple[Path, Pair],
) -> None:
    root, pair = two_clones
    fp = fingerprint(pair, root)
    swapped: Pair = {"firstFile": pair["secondFile"], "secondFile": pair["firstFile"]}
    assert fingerprint(swapped, root) == fp  # side order irrelevant
    assert "a.py@" in fp and "|b.py@" in fp  # repo-relative, sorted
    h1 = fp.split("|")[0].split("@")[1]
    h2 = fp.split("|")[1].split("@")[1]
    assert h1 == h2  # identical content → same hash (byte offsets correct)


def test_clone_classes_union_find_three_locations() -> None:
    pairs = [
        _pair("a.py", 1, 10, (0, 1), "b.py", 1, 10, (0, 1)),
        _pair("b.py", 5, 12, (0, 1), "c.py", 1, 10, (0, 1)),  # overlaps b.py 1-10
        _pair("d.py", 1, 5, (0, 1), "e.py", 1, 5, (0, 1)),
    ]
    sizes = sorted(len(c) for c in clone_classes(pairs))
    assert sizes == [2, 3]  # a+b+c merged via overlapping b intervals; d+e separate


def test_gate_red_on_new_debt_and_defers_the_shrink(
    tmp_path: Path, two_clones: tuple[Path, Pair], capsys: pytest.CaptureFixture[str]
) -> None:
    # A stale key is often the PRE-rotation twin of the very fingerprint reported
    # as new (its twin was deleted, or lines near it moved, so the content hash
    # changed). Shrinking it on THIS run makes the false "new" permanent after one
    # run — the gate must keep it until a run has nothing new.
    root, pair = two_clones
    baseline = tmp_path / "baseline.json"
    stale_key = "gone.py@0f|gone2.py@0f"
    baseline.write_text(json.dumps({"schema": 1, "entries": {stale_key: {}}}))
    rc = apply_gate([pair], baseline, root)
    assert rc == 1  # new fingerprint → red
    data = json.loads(baseline.read_text())
    assert stale_key in data["entries"]  # shrink deferred, not applied
    out = capsys.readouterr().out
    assert "shrink deferred" in out
    assert "--accept-pair" in out  # and the run says how to accept the rotation


def test_gate_shrinks_stale_once_nothing_is_new(
    tmp_path: Path, two_clones: tuple[Path, Pair]
) -> None:
    # The deferral is a delay, not a cancellation: the first run with zero new
    # fingerprints applies the shrink-only ratchet as before.
    root, pair = two_clones
    baseline = tmp_path / "baseline.json"
    stale_key = "gone.py@0f|gone2.py@0f"
    key = fingerprint(pair, root)
    baseline.write_text(json.dumps({"schema": 1, "entries": {stale_key: {}, key: {}}}))
    assert apply_gate([pair], baseline, root) == 0
    entries = json.loads(baseline.read_text())["entries"]
    assert stale_key not in entries and key in entries


def test_new_clone_print_carries_the_accept_key(
    tmp_path: Path, two_clones: tuple[Path, Pair], capsys: pytest.CaptureFixture[str]
) -> None:
    # Without the key on screen, accepting a rotated pair means hand-computing a
    # sha — which is why two Post-works hand-edited baseline.json instead.
    root, pair = two_clones
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"schema": 1, "entries": {}}))
    assert apply_gate([pair], baseline, root) == 1
    out = capsys.readouterr().out
    key = fingerprint(pair, root)
    assert f"key: {key}" in out
    assert f"--accept-pair '{key}'" in out


def test_accept_pair_rekeys_and_drops_the_stale_twin_in_one_write(
    tmp_path: Path, two_clones: tuple[Path, Pair]
) -> None:
    # The mechanized README hatch (a): old hash out, rotated hash in, ONE write,
    # zero hand-editing of baseline.json.
    root, pair = two_clones
    baseline = tmp_path / "baseline.json"
    stale_key = "gone.py@0f|gone2.py@0f"
    baseline.write_text(json.dumps({"schema": 1, "entries": {stale_key: {}}}))
    key = fingerprint(pair, root)
    assert _accept_pairs([pair], baseline, root, [key], None) == 0
    assert json.loads(baseline.read_text())["entries"] == {key: {}}
    assert apply_gate([pair], baseline, root) == 0  # and the gate is green after


def test_accept_pair_stamps_the_reason_as_waived(
    tmp_path: Path, two_clones: tuple[Path, Pair]
) -> None:
    root, pair = two_clones
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"schema": 1, "entries": {}}))
    key = fingerprint(pair, root)
    assert _accept_pairs([pair], baseline, root, [key], "twin deleted in f3") == 0
    entries = json.loads(baseline.read_text())["entries"]
    assert entries[key] == {"waived": "twin deleted in f3"}


def test_accept_pair_refuses_a_key_absent_from_the_scan(
    tmp_path: Path, two_clones: tuple[Path, Pair], capsys: pytest.CaptureFixture[str]
) -> None:
    # The hatch may only re-key debt the radar currently sees — otherwise it is a
    # back door for legalizing arbitrary entries (the ratchet never ADDS).
    root, pair = two_clones
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"schema": 1, "entries": {}}))
    assert _accept_pairs([pair], baseline, root, ["made.py@ff|up.py@ff"], None) == 1
    assert json.loads(baseline.read_text())["entries"] == {}  # untouched
    assert "not in this scan" in capsys.readouterr().out


def test_accept_pair_keeps_stale_while_another_new_pair_stands(
    tmp_path: Path, two_clones: tuple[Path, Pair]
) -> None:
    # Accepting one rotation must not wipe the twin of the OTHER new fingerprint —
    # the same defect one level down.
    root, pair = two_clones
    body = b"p = 7\nq = 8\nr = p * q\n"
    (tmp_path / "c.py").write_bytes(body)
    (tmp_path / "d.py").write_bytes(body + b"# tail\n")
    other = _pair(
        str(tmp_path / "c.py"),
        1,
        3,
        (0, len(body)),
        str(tmp_path / "d.py"),
        1,
        3,
        (0, len(body)),
    )
    baseline = tmp_path / "baseline.json"
    stale_key = "gone.py@0f|gone2.py@0f"
    baseline.write_text(json.dumps({"schema": 1, "entries": {stale_key: {}}}))
    key = fingerprint(pair, root)
    assert _accept_pairs([pair, other], baseline, root, [key], None) == 0
    entries = json.loads(baseline.read_text())["entries"]
    assert entries.keys() == {stale_key, key}  # stale survives the unaccepted new


def test_main_routes_accept_pair(
    tmp_path: Path,
    two_clones: tuple[Path, Pair],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tooling.dry.jscpd import gate

    root, pair = two_clones
    monkeypatch.setattr(gate, "REPO_ROOT", root)
    report = tmp_path / "jscpd-report.json"
    report.write_text(json.dumps({"duplicates": [pair]}))
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"schema": 1, "entries": {}}))
    key = fingerprint(pair, root)
    rc = gate.main(
        [
            str(report),
            "--baseline",
            str(baseline),
            "--accept-pair",
            key,
            "--reason",
            "rotated by the phase",
        ]
    )
    assert rc == 0
    assert json.loads(baseline.read_text())["entries"] == {
        key: {"waived": "rotated by the phase"}
    }


def test_gate_green_when_baselined_and_waived_preserved(
    tmp_path: Path, two_clones: tuple[Path, Pair]
) -> None:
    root, pair = two_clones
    baseline = tmp_path / "baseline.json"
    key = fingerprint(pair, root)
    baseline.write_text(
        json.dumps({"schema": 1, "entries": {key: {"waived": "legacy"}}})
    )
    assert apply_gate([pair], baseline, root) == 0
    assert json.loads(baseline.read_text())["entries"][key] == {"waived": "legacy"}


def test_gate_rejects_unknown_schema(
    tmp_path: Path, two_clones: tuple[Path, Pair]
) -> None:
    root, pair = two_clones
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"schema": 2, "entries": {}}))
    assert apply_gate([pair], baseline, root) == 1


def test_fingerprint_digest_is_whitespace_insensitive(tmp_path: Path) -> None:
    # Same tokens, different indentation/spacing → identical digest (a ruff/black
    # reformat of baselined debt must NOT flip its fingerprint); a real token change
    # → different digest. Guards the `.translate(delete=_WHITESPACE)` in _side_key.
    (tmp_path / "tight.py").write_bytes(b"x=1\ny=2\nz=x+y\n")
    (tmp_path / "loose.py").write_bytes(b"x = 1\n    y = 2\nz = x + y\n")
    (tmp_path / "changed.py").write_bytes(b"x=1\ny=2\nz=x-y\n")

    def digest(name: str) -> str:
        data = (tmp_path / name).read_bytes()
        return _side_key(_side_at(name, len(data)), tmp_path)[1]

    assert digest("tight.py") == digest("loose.py")  # whitespace-only → stable
    assert digest("tight.py") != digest("changed.py")  # token change (+ → -) flips


@pytest.mark.parametrize(
    "report_payload",
    [
        {"duplicates": 42},  # wrong type
        {"statistics": {}},  # key missing entirely
        ["not", "an", "object"],  # report not an object
    ],
)
def test_main_reds_on_malformed_report_shape(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    report_payload: object,
) -> None:
    # The report is parsed-then-trusted (casts owner-pinned) — a shape floor at
    # the boundary must RED with a clear message, never crash deeper in.
    from tooling.dry.jscpd.gate import main

    report = tmp_path / "jscpd-report.json"
    report.write_text(json.dumps(report_payload))
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"schema": 1, "entries": {}}))
    rc = main([str(report), "--baseline", str(baseline)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "malformed report" in out


def test_gate_reds_without_wiping_when_scan_collapses_to_zero(tmp_path: Path) -> None:
    # 0 pairs against a non-empty baseline = broken radar (config/version/path drift),
    # NOT a mass heal: the gate must RED and leave the baseline intact, never silently
    # rewrite it to empty and pass GREEN.
    baseline = tmp_path / "baseline.json"
    key = "a.py@0f|b.py@0f"
    baseline.write_text(json.dumps({"schema": 1, "entries": {key: {}}}))
    assert apply_gate([], baseline, tmp_path) == 1  # RED
    assert key in json.loads(baseline.read_text())["entries"]  # baseline preserved
