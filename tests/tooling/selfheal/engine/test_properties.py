"""Property-based tests (hypothesis) for the engine's pure logic.

Post-work step 4: the batching invariants (D22 leases) and the fail-closed
parse promises are contracts that must hold for ALL inputs, not just the
hand-picked examples in the unit tests.
"""

from __future__ import annotations

import json

from hypothesis import given, settings
from hypothesis import strategies as st

from tooling.selfheal.engine.claude_proc import _parse_outcome, sum_model_usage_tokens
from tooling.selfheal.engine.conductor import _read_retro_accounting
from tooling.selfheal.engine.repair_queue import (
    QueuedRepair,
    batch_by_nonoverlap,
    overlaps,
    parse_probe,
    split_ready,
)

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


def _repair(repair_id: int, path: str | None, probe: str | None) -> QueuedRepair:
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
    )


_REPAIRS = st.lists(
    st.builds(
        _repair,
        repair_id=st.integers(min_value=1, max_value=10_000),
        path=_PATHS | st.none(),
        probe=st.sampled_from(["cmd: true", "text: opinion", "junk", None]),
    ),
    max_size=12,
)


@given(a=_PATHS, b=_PATHS)
def test_overlaps_is_symmetric_and_reflexive(a: str, b: str) -> None:
    assert overlaps(a, b) == overlaps(b, a)
    assert overlaps(a, a)


@given(repairs=_REPAIRS)
def test_split_ready_is_an_exact_partition(repairs: list[QueuedRepair]) -> None:
    ready, skipped = split_ready(tuple(repairs))
    assert sorted(r.repair_id for r in ready + skipped) == sorted(
        r.repair_id for r in repairs
    )
    assert all(
        r.artifact_path is not None and parse_probe(r.probe) is not None for r in ready
    )
    assert all(r.artifact_path is None or parse_probe(r.probe) is None for r in skipped)


@given(repairs=_REPAIRS, max_parallel=st.integers(min_value=1, max_value=4))
def test_batching_places_everything_once_without_overlap(
    repairs: list[QueuedRepair], max_parallel: int
) -> None:
    batches = batch_by_nonoverlap(tuple(repairs), max_parallel=max_parallel)
    flat = [r for batch in batches for r in batch]
    assert sorted(id(r) for r in flat) == sorted(id(r) for r in repairs)
    for batch in batches:
        assert len(batch) <= max_parallel
        for i, first in enumerate(batch):
            for second in batch[i + 1 :]:
                assert not overlaps(
                    first.artifact_path or "", second.artifact_path or ""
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
@given(raw=_JSON_OBJECTS)
def test_read_retro_accounting_never_fails_the_run(
    raw: dict[str, object], tmp_path_factory: object
) -> None:
    import pytest

    factory = tmp_path_factory
    assert isinstance(factory, pytest.TempPathFactory)
    repo_root = factory.mktemp("retro-repo")
    from datetime import UTC, datetime

    log_dir = repo_root / "others" / "retro"
    log_dir.mkdir(parents=True, exist_ok=True)
    log = log_dir / f"{datetime.now(UTC).date().isoformat()}.json"
    log.write_text(json.dumps(raw), encoding="utf-8")
    cost, tokens = _read_retro_accounting(repo_root)
    assert isinstance(cost, float)
    assert isinstance(tokens, int)
