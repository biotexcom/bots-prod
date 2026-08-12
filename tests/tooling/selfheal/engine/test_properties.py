"""Property-based tests (hypothesis) for the engine's pure logic.

Post-work step 4: the batching invariants (D22 leases) and the fail-closed
parse promises are contracts that must hold for ALL inputs, not just the
hand-picked examples in the unit tests.
"""

from __future__ import annotations

import json
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import get_args

from hypothesis import given, settings
from hypothesis import strategies as st

from tooling.selfheal.engine.claude_proc import _parse_outcome, sum_model_usage_tokens
from tooling.selfheal.engine.interlocks import DOOR_KEYS
from tooling.selfheal.engine.launchers import parse_json_result
from tooling.selfheal.engine.repair_queue import (
    QueuedRepair,
    overlaps,
    parse_probe,
    pick_next_ready,
    split_ready,
)
from tooling.selfheal.engine.shadow_bundle import (
    ExpectedDivergence,
    ShadowEvent,
    ShadowManifest,
    ShadowStage,
    ShadowVerdict,
    parse_shadow_events,
    read_manifest,
    tally_rung,
    write_manifest,
)
from tooling.selfheal.engine.worktrees import _in_scope

_SEGMENT = st.text(
    alphabet=st.characters(codec="ascii", exclude_characters="/\x00"),
    min_size=1,
    max_size=8,
)
_PATHS = st.lists(_SEGMENT, min_size=1, max_size=4).map("/".join)

_JSON_VALUES = st.recursive(
    st.none()
    | st.booleans()
    | st.integers()
    | st.floats(allow_nan=False, allow_infinity=False)
    | st.text(max_size=20),
    lambda children: (
        st.lists(children, max_size=3)
        | st.dictionaries(st.text(max_size=10), children, max_size=3)
    ),
    max_leaves=10,
)
_JSON_OBJECTS = st.dictionaries(
    st.sampled_from(
        [
            "is_error",
            "session_id",
            "total_cost_usd",
            "modelUsage",
            "num_turns",
            "result",
            "subtype",
            "other",
        ]
    ),
    _JSON_VALUES,
    max_size=8,
)


def _repair(
    repair_id: int,
    path: str | None,
    probe: str | None,
    kind: str,
    has_battery: bool,
) -> QueuedRepair:
    return QueuedRepair(
        repair_id=repair_id,
        artifact_id=None,
        artifact_path=path,
        repair_class="t",
        probe=probe,
        red_evidence="e",
        attempts=0,
        hard=False,
        priority_rank=2,
        kind=kind,
        world="dev",
        has_battery=has_battery,
    )


_REPAIRS = st.lists(
    st.builds(
        _repair,
        repair_id=st.integers(min_value=1, max_value=10_000),
        path=_PATHS | st.none(),
        probe=st.sampled_from(["cmd: true", "text: opinion", "junk", None]),
        kind=st.sampled_from(["rule", "skill", "hook", "command"]),
        has_battery=st.booleans(),
    ),
    max_size=12,
)


@given(a=_PATHS, b=_PATHS)
def test_overlaps_is_symmetric_and_reflexive(a: str, b: str) -> None:
    assert overlaps(a, b) == overlaps(b, a)
    assert overlaps(a, a)


@given(repairs=_REPAIRS)
def test_split_ready_is_an_exact_partition(repairs: list[QueuedRepair]) -> None:
    """Every row lands in exactly one bucket, and every skip states why."""
    doors = dict.fromkeys(DOOR_KEYS, "open")
    ready, skipped = split_ready(tuple(repairs), doors=doors)
    assert sorted(
        [r.repair_id for r in ready] + [s.repair.repair_id for s in skipped]
    ) == sorted(r.repair_id for r in repairs)
    assert all(
        r.artifact_path is not None and parse_probe(r.probe) is not None for r in ready
    )
    assert all(s.reason for s in skipped)


@given(
    pending=st.lists(
        st.lists(_PATHS, min_size=1, max_size=3).map(frozenset), max_size=6
    ),
    in_flight=st.lists(_PATHS, max_size=4),
)
def test_pick_next_ready_never_returns_a_conflicting_row(
    pending: list[frozenset[str]], in_flight: list[str]
) -> None:
    """The lease invariant, for ALL inputs: what is picked is free to run."""
    index = pick_next_ready(pending, in_flight)
    if index is None:
        assert all(
            any(overlaps(path, leased) for path in row for leased in in_flight)
            for row in pending
        )
        return
    assert not any(
        overlaps(path, leased) for path in pending[index] for leased in in_flight
    )
    # FIRST eligible, never an arbitrary one — D22 order is the queue's order.
    assert all(
        any(overlaps(path, leased) for path in earlier for leased in in_flight)
        for earlier in pending[:index]
    )


@given(probe=st.text(max_size=40) | st.none())
def test_parse_probe_never_raises(probe: str | None) -> None:
    spec = parse_probe(probe)
    if spec is not None:
        assert spec.tier in ("fact", "model_opinion")


@settings(max_examples=200)
@given(raw=_JSON_OBJECTS)
def test_parse_outcome_never_raises_on_any_json_object(
    raw: dict[str, object],
) -> None:
    outcome = _parse_outcome(json.dumps(raw))
    # Accounting from an untrusted payload is never negative — a garbled
    # negative cost would silently widen the run's budget cap.
    assert outcome.cost_usd >= 0.0
    assert outcome.tokens >= 0


@given(usage=_JSON_VALUES)
def test_sum_model_usage_tokens_never_raises(usage: object) -> None:
    assert isinstance(sum_model_usage_tokens(usage), int)


@settings(max_examples=50)
@given(
    raw=st.dictionaries(
        st.text(max_size=10),
        st.none() | st.booleans() | st.integers() | st.text(max_size=20),
        max_size=4,
    )
)
def test_a_json_object_carrying_no_array_yields_no_rows(
    raw: dict[str, object],
) -> None:
    # Successor of the ф3 retro-log reader: a work that answers with an
    # OBJECT instead of the contracted array produces no rows rather than
    # inventing them. (An object that nests an array of objects is a
    # different case — the extractor deliberately reads the array out of
    # surrounding prose, which the unit tests pin.)
    assert parse_json_result(json.dumps(raw)) == []


@settings(max_examples=50)
@given(text=st.text())
def test_parse_json_result_never_raises_on_arbitrary_text(text: str) -> None:
    result = parse_json_result(text)

    assert isinstance(result, list)
    assert all(isinstance(item, dict) for item in result)


_SCOPE_PATHS = st.sampled_from(
    [
        "art/x.md",
        "art/x.md.bak",
        "art/nested/deep.md",
        "tests/test_a.py",
        "tests/deep/test_b.py",
        "libs/other.py",
        ".claude/settings.json",
        "art",
    ]
)


@given(paths=st.lists(_SCOPE_PATHS, max_size=8), declared=_SCOPE_PATHS)
def test_diff_scope_output_is_a_subset_that_excludes_everything_in_scope(
    paths: list[str], declared: str
) -> None:
    """The rejection list only ever contains genuinely out-of-scope inputs."""
    outside = tuple(p for p in paths if not _in_scope(p, declared))

    assert set(outside) <= set(paths)
    for path in outside:
        assert path != declared
        assert not path.startswith(declared.rstrip("/") + "/")
        assert not path.startswith("tests/")
    # and nothing in scope was dropped from the accepted remainder
    for path in paths:
        if path == declared or path.startswith("tests/"):
            assert path not in outside


_TAGS = st.text(
    alphabet=st.characters(codec="ascii", categories=("L", "N")),
    min_size=1,
    max_size=8,
)
_DIVERGENCES = st.lists(
    st.builds(ExpectedDivergence, tag=_TAGS, description=st.text(max_size=20)),
    max_size=3,
    unique_by=lambda d: d.tag,
).map(tuple)
_STAMPS = st.none() | st.datetimes() | st.datetimes(timezones=st.just(UTC))
_MANIFESTS = st.builds(
    ShadowManifest,
    stage=st.sampled_from(ShadowStage),
    repair_id=st.integers(min_value=1, max_value=10_000),
    expected_divergences=_DIVERGENCES,
    old_sha=st.text(max_size=16) | st.none(),
    installed_at=_STAMPS,
    stage_since=_STAMPS,
)


@settings(max_examples=50)
@given(manifest=_MANIFESTS)
def test_shadow_manifest_write_read_round_trips_for_any_manifest(
    manifest: ShadowManifest,
) -> None:
    """`shadow.json` is rewritten at every stage flip and re-read weeks later —
    a field the writer drops or the reader mangles would silently reset a rung."""
    with tempfile.TemporaryDirectory() as bundle:
        write_manifest(Path(bundle), manifest)
        assert read_manifest(Path(bundle)) == manifest


_EVENT_LINES = st.builds(
    lambda hook, stage, verdict, tag: json.dumps(
        {
            "ts": "2026-08-15T03:20:00Z",
            "hook": hook,
            "stage": stage,
            "verdict": verdict,
            "tag": tag,
        }
    ),
    hook=st.sampled_from(["demo-gate", "other-gate"]),
    stage=st.sampled_from(["shadow", "warn", "bogus"]),
    verdict=st.sampled_from([*get_args(ShadowVerdict), "bogus"]),
    tag=st.text(max_size=6),
)


@settings(max_examples=100)
@given(lines=st.lists(st.text(max_size=80) | _EVENT_LINES, max_size=10))
def test_parse_shadow_events_never_raises_on_arbitrary_lines(
    lines: list[str],
) -> None:
    """The log is appended by parallel sessions; a torn or foreign line costs
    one event, never the window (the `898769d41` parser contract)."""
    events = parse_shadow_events(lines, hook="demo-gate")

    assert all(event.hook == "demo-gate" for event in events)


@given(
    verdicts=st.lists(st.sampled_from(get_args(ShadowVerdict)), max_size=20),
    cut=st.integers(min_value=0, max_value=20),
)
def test_a_tally_is_an_exact_partition_of_the_window(
    verdicts: list[ShadowVerdict], cut: int
) -> None:
    """Wherever the stage flip lands — between events or exactly ON one —
    every windowed event lands in exactly one bucket."""
    start = datetime(2026, 1, 1, tzinfo=UTC)
    events = tuple(
        ShadowEvent(
            ts=start + timedelta(days=i),
            hook="demo-gate",
            stage=ShadowStage.SHADOW,
            verdict=verdict,
        )
        for i, verdict in enumerate(verdicts)
    )

    since = start + timedelta(days=cut)
    tally = tally_rung(events, since=since)

    assert tally.firings == sum(1 for e in events if e.ts >= since)
    assert (
        tally.agreements + tally.intended + tally.disagreements + tally.errors
        == tally.firings
    )
