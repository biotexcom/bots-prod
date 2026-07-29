"""The Saturday works leg — the digest renderer and the ingest verbs."""

from __future__ import annotations

import asyncio

from hypothesis import given, settings
from hypothesis import strategies as st

from tooling.selfheal.engine import works as works_mod
from tooling.selfheal.model import CloseLabel
from tooling.selfheal.store import RepairSeed


def test_retro_digest_holds_100_rows_before_truncating() -> None:
    """The digest cap fits a full deduped proposal shelf (owner ask 2026-07-25)."""

    def _rows(n: int) -> list[dict[str, object]]:
        return [
            {"id": i, "repair_class": "x", "red_evidence": f"e{i}"} for i in range(n)
        ]

    full = works_mod.build_retro_digest(_rows(100), [])
    assert "more rows" not in full
    assert "e99" in full

    truncated = works_mod.build_retro_digest(_rows(120), [])
    assert "... and 20 more rows" in truncated


class _RecordingStore:
    """Captures what ingest_retro did, without a database."""

    def __init__(self) -> None:
        self.equipped: list[tuple[int, str, str]] = []
        self.closed: list[tuple[int, str, str]] = []
        self.seeds: list[RepairSeed] = []
        self.next_id = 100

    async def equip_repair(
        self, repair_id: int, *, action: str, probe: str, ripe_hits: int = 3
    ) -> bool:
        self.equipped.append((repair_id, action, probe))
        return True

    async def close_repair(
        self, repair_id: int, *, label: CloseLabel, reason: str
    ) -> None:
        self.closed.append((repair_id, label.value, reason))

    async def insert_repair_seed(self, seed: RepairSeed) -> int:
        self.seeds.append(seed)
        self.next_id += 1
        return self.next_id


async def test_equip_verb_equips_an_existing_row() -> None:
    store = _RecordingStore()

    written = await works_mod.ingest_retro(
        store,
        [{"equip": {"id": 42, "action": "do X", "probe": "cmd: true"}}],
        run_id=1,
    )

    assert written == 1
    assert store.equipped == [(42, "do X", "cmd: true")]
    assert store.seeds == []


async def test_cluster_verb_opens_one_row_and_closes_members() -> None:
    """Three rows that are ONE finding become one task, each member reasoned."""
    store = _RecordingStore()

    written = await works_mod.ingest_retro(
        store,
        [
            {
                "cluster": {
                    "ids": [24, 93, 161],
                    "action": "add the drift-lock",
                    "probe": "cmd: true",
                    "artifact": "tests/test_rule_guards_drift.py",
                }
            }
        ],
        run_id=1,
    )

    assert written == 1
    assert len(store.seeds) == 1
    assert [c[0] for c in store.closed] == [24, 93, 161]
    assert all(c[1] == "became_task" for c in store.closed)
    assert all("clustered into repair 101" in c[2] for c in store.closed)


async def test_reject_verb_closes_with_the_reason() -> None:
    store = _RecordingStore()

    written = await works_mod.ingest_retro(
        store,
        [{"reject": {"id": 77, "reason": "not worth the churn"}}],
        run_id=1,
    )

    assert written == 1
    assert store.closed == [(77, "rejected", "not worth the churn")]


async def test_unknown_verb_writes_nothing() -> None:
    store = _RecordingStore()

    written = await works_mod.ingest_retro(
        store,
        [{"delete_everything": {"id": 1}}],
        run_id=1,
    )

    assert written == 0
    assert (store.equipped, store.closed, store.seeds) == ([], [], [])


async def test_a_malformed_item_never_raises() -> None:
    """Fail-closed on foreign text: warn and skip, never crash the run."""
    store = _RecordingStore()

    written = await works_mod.ingest_retro(
        store,
        [
            {"equip": {"id": "not-a-number", "action": "x", "probe": "cmd: true"}},
            {"reject": {"reason": "no id at all"}},
            {"cluster": {"ids": [], "action": "a", "probe": "cmd: true"}},
            "not even a dict",  # type: ignore[list-item]  # malformed on purpose
            {"equip": {"id": 5, "action": "ok", "probe": "cmd: true"}},
        ],
        run_id=1,
    )

    assert written == 1  # only the last, well-formed item counted
    assert store.equipped == [(5, "ok", "cmd: true")]


_FOREIGN_ITEMS = st.recursive(
    st.none() | st.booleans() | st.integers() | st.text(max_size=15),
    lambda children: st.lists(children, max_size=3)
    | st.dictionaries(st.text(max_size=8), children, max_size=3),
    max_leaves=8,
)


@settings(max_examples=50)
@given(items=st.lists(_FOREIGN_ITEMS, max_size=6))
def test_ingest_retro_never_raises_on_arbitrary_shapes(items: list[object]) -> None:
    """The fail-closed promise holds for ALL foreign shapes, not five examples."""
    store = _RecordingStore()
    written = asyncio.run(
        works_mod.ingest_retro(store, items, run_id=1)  # type: ignore[arg-type]
    )
    assert 0 <= written <= len(items)
