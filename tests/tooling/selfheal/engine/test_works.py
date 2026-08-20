"""The Saturday works leg — the digest renderer and the ingest verbs."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import asyncpg
import pytest
import structlog
from hypothesis import given, settings
from hypothesis import strategies as st

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.engine import conductor as conductor_mod
from tooling.selfheal.engine import works as works_mod
from tooling.selfheal.engine.limits import FROZEN_LIMITS
from tooling.selfheal.model import CloseLabel
from tooling.selfheal.store import RepairSeed, SelfhealStore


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


def test_retro_digest_carries_parked_rows_with_the_refusal() -> None:
    # Run 17 gap (journal 365): parked rows were invisible to the retro —
    # their only automatic exit was the 90-day expiry. The digest now shows
    # each with the verifier's last refusal, so the verbs can advance them.
    parked = [
        {
            "id": 245,
            "repair_class": "hook-defect",
            "attempts": 2,
            "action": "three-part hook + shared lib fix",
            "probe": "cmd: bash battery.sh",
            "verdict_reason": "only 1 of 3 prescribed parts is done",
        },
        {
            "id": 24,
            "repair_class": "naked-promise",
            "attempts": 2,
            "action": "add the timeout drift-lock",
            "probe": "cmd: uv run pytest -q",
            "verdict_reason": None,
        },
    ]

    digest = works_mod.build_retro_digest([], [], parked)

    header = "PARKED (id | attempts | action | probe | verifier's last refusal):"
    assert header in digest
    assert "245 | 2 | three-part hook + shared lib fix" in digest
    assert "only 1 of 3 prescribed parts is done" in digest
    assert "24 | 2 |" in digest and "(none recorded)" in digest

    empty = works_mod.build_retro_digest([], [], [])
    assert "PARKED" in empty  # the section renders even when empty


class _RecordingStore:
    """Captures what ingest_retro did, without a database."""

    def __init__(self) -> None:
        self.equipped: list[tuple[int, str, str]] = []
        self.closed: list[tuple[int, str, str]] = []
        self.seeds: list[RepairSeed] = []
        self.meta_merges: list[tuple[int, dict[str, object]]] = []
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

    async def merge_repair_meta(self, repair_id: int, meta: dict[str, object]) -> None:
        self.meta_merges.append((repair_id, meta))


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


async def test_a_rejected_cluster_stashes_its_full_equipment() -> None:
    # Run 96: the cluster equipping repair 1239 was rejected with a 200-char
    # log line naming no field, and the equipment was simply gone (repair
    # 1315). The named row must carry the full payload + the field diagnosis.
    store = _RecordingStore()
    payload = {
        "ids": [1239],
        "action": "Write the seeder's door-reset trap into the rule",
        "probe": "test -e something",  # not cmd:/text: shaped -> rejected
        "artifact": "tooling/selfheal/seed_estate.py",
    }

    written = await works_mod.ingest_retro(store, [{"cluster": payload}], run_id=96)

    assert written == 0 and store.seeds == []
    ((repair_id, meta),) = store.meta_merges
    stash = meta["retro_rejected_equipment"]
    assert isinstance(stash, dict)
    assert repair_id == 1239
    assert stash["missing"] == ["probe"]
    assert stash["payload"] == payload
    assert stash["run_id"] == 96


async def test_a_rejected_equip_names_its_missing_fields() -> None:
    store = _RecordingStore()

    written = await works_mod.ingest_retro(
        store, [{"equip": {"id": 42, "probe": "cmd: true"}}], run_id=7
    )

    assert written == 0
    ((repair_id, meta),) = store.meta_merges
    stash = meta["retro_rejected_equipment"]
    assert isinstance(stash, dict)
    assert repair_id == 42
    assert stash["missing"] == ["action"]


async def test_reject_verb_closes_with_the_reason() -> None:
    store = _RecordingStore()

    written = await works_mod.ingest_retro(
        store,
        [{"reject": {"id": 77, "reason": "not worth the churn"}}],
        run_id=1,
    )

    assert written == 1
    assert store.closed == [(77, "rejected", "not worth the churn")]


async def test_bot_task_verb_closes_marked_for_the_dev_cycle() -> None:
    # Run 16: a fix ordering apps/ edits is dev-cycle work — the row closes
    # became_task WITH the bot_code marker so the report hands it over.
    store = _RecordingStore()

    written = await works_mod.ingest_retro(
        store,
        [{"bot_task": {"id": 91, "reason": "renames live in apps/potential"}}],
        run_id=1,
    )

    assert written == 1
    assert store.meta_merges == [(91, {"bot_code": True})]
    assert len(store.closed) == 1
    closed_id, label, reason = store.closed[0]
    assert (closed_id, label) == (91, "became_task")
    assert "outside the machine's estate remit" in reason
    assert "renames live in apps/potential" in reason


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


async def test_equip_verb_with_an_unprefixed_probe_is_skipped() -> None:
    """A probe the queue cannot parse must never reach the store (DB law)."""
    store = _RecordingStore()

    written = await works_mod.ingest_retro(
        store,
        [{"equip": {"id": 42, "action": "do X", "probe": "just do it somehow"}}],
        run_id=1,
    )

    assert written == 0
    assert store.equipped == []


async def test_cluster_verb_without_an_artifact_is_skipped() -> None:
    """A cluster births an OPEN row, and open rows need an artifact (DB law)."""
    store = _RecordingStore()

    written = await works_mod.ingest_retro(
        store,
        [{"cluster": {"ids": [1, 2], "action": "a", "probe": "cmd: true"}}],
        run_id=1,
    )

    assert written == 0
    assert (store.seeds, store.closed) == ([], [])


async def test_a_db_refused_verb_degrades_instead_of_crashing(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """Shape-valid but law-refused (unresolvable artifact) skips, never raises.

    The verbs mirror the DB law they can see (probe prefix, artifact named);
    what they cannot see — does the artifact path RESOLVE to a passport row —
    only the CHECK knows. That refusal must degrade the item, not kill the
    Saturday run (the module's own "never kills the run" promise).
    """
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)

    with structlog.testing.capture_logs() as logs:
        written = await works_mod.ingest_retro(
            store,
            [
                {
                    "cluster": {
                        "ids": [1],
                        "action": "a",
                        "probe": "cmd: true",
                        "artifact": "no/such/artifact.md",
                    }
                }
            ],
            run_id=1,
        )

    assert written == 0
    # Runs 19-20: 7 refusals per run with the path unlogged — blind on both
    # sides. The warning must NAME the refused artifact.
    refused = [e for e in logs if e["event"] == "retro_item_refused_by_db"]
    assert [(e["verb"], e["artifact"]) for e in refused] == [
        ("cluster", "no/such/artifact.md")
    ]


_FOREIGN_ITEMS = st.recursive(
    st.none() | st.booleans() | st.integers() | st.text(max_size=15),
    lambda children: (
        st.lists(children, max_size=3)
        | st.dictionaries(st.text(max_size=8), children, max_size=3)
    ),
    max_leaves=8,
)


@settings(max_examples=50)
@given(items=st.lists(_FOREIGN_ITEMS, max_size=6))
def test_ingest_retro_never_raises_on_arbitrary_shapes(items: list[object]) -> None:
    """The fail-closed promise holds for ALL foreign SHAPES.

    The recording fake can never raise, so this proves shape-handling only —
    the store-refusal path (a CheckViolationError from the real DB) is pinned
    separately by `test_a_db_refused_verb_degrades_instead_of_crashing`.
    """
    store = _RecordingStore()
    written = asyncio.run(
        works_mod.ingest_retro(store, items, run_id=1)  # type: ignore[arg-type]
    )
    assert 0 <= written <= len(items)


async def test_split_verb_turns_one_bundle_into_one_row_per_deliverable() -> None:
    """The verb the retro never had (runs 78-80).

    Its prompt has ordered splitting since f3 — «an action naming more than ~3
    files or independent parts will not fit one fixer lease» — but the verb
    table offered only `cluster`, which MERGES. The retro could not comply
    with its own instruction, so every multi-part work order went out whole
    and every one of them failed: 0.85 per deliverable compounds to ~0.5 over
    four, and two attempts cannot beat that.

    One parent row becomes N rows, each with ONE deliverable, its own probe
    and its own artifact; the parent closes as `became_task`, like a cluster's
    members do.
    """
    store = _RecordingStore()

    written = await works_mod.ingest_retro(
        store,
        [
            {
                "split": {
                    "id": 719,
                    "parts": [
                        {
                            "action": "extend the refusal message with the route",
                            "probe": "cmd: true",
                            "artifact": ".claude/hooks/block-git-push.sh",
                        },
                        {
                            "action": "let a dot-remote through, declare the tag",
                            "probe": "cmd: true",
                            "artifact": ".claude/hooks/block-git-push.sh",
                        },
                        {
                            "action": "state the merge route in the sessions block",
                            "probe": "text: dev-setup.md names the route",
                            "artifact": ".claude/rules/dev-setup.md",
                        },
                    ],
                }
            }
        ],
        run_id=7,
    )

    assert written == 1
    assert len(store.seeds) == 3
    # Each child carries ONE deliverable and its own home.
    assert [s.artifact_path for s in store.seeds] == [
        ".claude/hooks/block-git-push.sh",
        ".claude/hooks/block-git-push.sh",
        ".claude/rules/dev-setup.md",
    ]
    assert all(s.status.value == "open" for s in store.seeds)
    # Seed keys must differ, or the second child is silently dropped.
    assert len({s.seed_key for s in store.seeds}) == 3
    # The parent is retired exactly like a cluster's members.
    assert [c[0] for c in store.closed] == [719]
    assert store.closed[0][1] == "became_task"
    assert "split into 3" in store.closed[0][2]


async def test_a_split_with_one_part_is_refused() -> None:
    """A split that splits nothing is a mis-shaped payload, not a no-op: it
    would retire the parent and hand its work to a single child, losing the
    parent's attempt history for no gain."""
    store = _RecordingStore()

    written = await works_mod.ingest_retro(
        store,
        [
            {
                "split": {
                    "id": 5,
                    "parts": [
                        {
                            "action": "do the one thing",
                            "probe": "cmd: true",
                            "artifact": ".claude/rules/x.md",
                        }
                    ],
                }
            }
        ],
        run_id=7,
    )

    assert written == 0
    assert store.seeds == [] and store.closed == []


async def test_split_parts_are_chained_so_a_later_half_waits_for_the_earlier() -> None:
    """Run 81's second lesson: the parts have an ORDER and nothing carried it.

    Repair 972 was split into a behaviour half and a coverage half. The
    coverage row's own prescription began "Part 2 of 2 — the coverage half,
    executable after the resolution part lands"; its predecessor had just been
    shelved; the queue launched it anyway; the battery answered "no candidate
    bundle for .claude/hooks/dev-ledger-gate.sh" and both attempts died
    proving it could not cover behaviour that does not exist. The parent
    finished with BOTH halves on the shelf.
    """
    store = _RecordingStore()

    written = await works_mod.ingest_retro(
        store,
        [
            {
                "split": {
                    "id": 972,
                    "parts": [
                        {
                            "action": "resolve the message before grepping it",
                            "probe": "cmd: true",
                            "artifact": ".claude/hooks/dev-ledger-gate.sh",
                        },
                        {
                            "action": "add the battery scenarios for it",
                            "probe": "cmd: true",
                            "artifact": ".claude/hooks/dev-ledger-gate.sh",
                        },
                    ],
                }
            }
        ],
        run_id=7,
    )

    assert written == 1
    first, second = store.seeds
    assert "after" not in first.meta, "the first part waits for nobody"
    # 101 is the id _RecordingStore handed the first insert.
    assert second.meta["after"] == 101


async def test_an_independent_part_breaks_the_chain() -> None:
    """Strict by default, but not blindly: repair 719's second half said
    "independent of the refusal-message part" in its own text and passed on
    its FIRST attempt. Forcing it to wait would have serialised work that had
    no reason to wait, and shelved it for free if the first half had failed.
    """
    store = _RecordingStore()

    await works_mod.ingest_retro(
        store,
        [
            {
                "split": {
                    "id": 719,
                    "parts": [
                        {
                            "action": "extend the refusal message with the route",
                            "probe": "cmd: true",
                            "artifact": ".claude/hooks/block-git-push.sh",
                        },
                        {
                            "action": "let a purely local push through",
                            "probe": "cmd: true",
                            "artifact": ".claude/hooks/block-git-push.sh",
                            "independent": True,
                        },
                        {
                            "action": "cover both in the battery",
                            "probe": "cmd: true",
                            "artifact": ".claude/hooks/block-git-push.sh",
                        },
                    ],
                }
            }
        ],
        run_id=7,
    )

    first, independent, third = store.seeds
    assert "after" not in first.meta
    assert "after" not in independent.meta
    # An opted-out part is no link either: the third waits on the FIRST, the
    # last part that actually has to land before it.
    assert third.meta["after"] == 101


def test_a_non_hermetic_probe_is_screened_out_with_a_correctable_reason() -> None:
    """The gate already refuses such a row at the queue; screening it HERE is
    what makes the refusal correctable.

    Runs 89-92 burned ten attempts on orders whose probe began
    `cd /root/clinic-bot` — it judges the shared checkout, never the worktree
    the fix was written to. The queue catches them, but a caught row is a dead
    end: it sits until a human rewrites it. Catching it at the moment of
    writing means the author is still there to be asked.
    """
    items = [
        {
            "equip": {
                "id": 42,
                "action": "do X",
                "probe": "cmd: cd /root/clinic-bot && pytest -q",
            }
        },
        {"equip": {"id": 43, "action": "do Y", "probe": "cmd: pytest -q"}},
    ]

    kept, refused = works_mod.screen_items(items)  # type: ignore[arg-type]

    assert kept == [items[1]], "the hermetic one goes straight through"
    assert [r.reason for r in refused] == ["probe_not_hermetic"]
    assert refused[0].item is items[0]


def test_screening_leaves_alone_what_it_has_no_opinion_on() -> None:
    """Only the probe is screened here. A malformed verb, an unknown verb or a
    missing field is `ingest_retro`'s business and must not be re-asked — the
    author cannot fix what the screen never complained about."""
    items = [
        {"reject": {"id": 7, "reason": "not a defect"}},
        {"bot_task": {"id": 8, "reason": "apps/ code"}},
        {"nonsense": {}},
    ]

    kept, refused = works_mod.screen_items(items)  # type: ignore[arg-type]

    assert kept == items
    assert refused == []


async def test_a_refused_item_goes_back_to_its_author_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The loop, end to end: refuse -> re-ask -> ingest the correction.

    Before this, a refused item was a dead end — the queue's gate caught it
    and a human rewrote it by hand. The author is right there and fixes it
    reliably when told why (3 of 3, live, 2026-08-18), so asking costs one
    cheap turn and saves a person.

    ONE round: the corrected batch is ingested as-is. A second refusal is a
    shelf, not another conversation.
    """
    bad = {
        "equip": {
            "id": 42,
            "action": "widen the scan",
            "probe": "cmd: cd /root/clinic-bot && pytest -q",
        }
    }
    good = {"equip": {"id": 42, "action": "widen the scan", "probe": "cmd: pytest -q"}}
    answers = iter([json.dumps([bad]), json.dumps([good])])
    asked: list[str] = []

    async def _run(launch: object, *, claude_bin: str) -> object:
        prompt = launch.argv[launch.argv.index("-p") + 1]  # type: ignore[attr-defined]
        asked.append(prompt)
        return SimpleNamespace(
            ok=True,
            result_text=next(answers),
            cost_usd=0.1,
            tokens=10,
            session_id=None,
            error=None,
        )

    store = _RecordingStore()
    monkeypatch.setattr(works_mod, "run_claude", _run)

    written = await works_mod.run_one_work(
        name="retro",
        launch=SimpleNamespace(argv=("claude", "-p", "the retro prompt")),  # type: ignore[arg-type]
        ingest=works_mod.ingest_retro,
        store=store,  # type: ignore[arg-type]
        config=SimpleNamespace(  # type: ignore[arg-type]
            claude_bin="claude", repo_root=tmp_path, limits=FROZEN_LIMITS
        ),
        run_id=1,
        tally=conductor_mod._Tally(),
    )

    assert written == 1, "the corrected item lands"
    assert store.equipped == [(42, "widen the scan", "cmd: pytest -q")]
    assert len(asked) == 2, "asked once, then re-asked exactly once"
    assert "probe_not_hermetic" in asked[1]
