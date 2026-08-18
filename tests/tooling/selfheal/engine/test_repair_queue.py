"""Queue read side: probe tiers, readiness split, D22 ordering + batching."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import asyncpg
import pytest

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.engine.interlocks import DOOR_KEYS
from tooling.selfheal.engine.repair_queue import (
    QueuedRepair,
    conflict_paths,
    extract_prescription_paths,
    fetch_artifact_registry,
    fetch_home_skill_repairs,
    fetch_open_repairs,
    grant_roots,
    is_home_skill,
    overlaps,
    parse_probe,
    paths_report,
    pick_next_ready,
    shadow_lease_roots,
    split_ready,
)
from tooling.selfheal.model import FoundBy, Kind, RepairStatus, World
from tooling.selfheal.store import ArtifactSeed, RepairSeed, SelfhealStore

_ALL_OPEN = dict.fromkeys(DOOR_KEYS, "open")


def _qr(
    i: int,
    path: str | None,
    probe: str | None = "cmd: true",
    action: str | None = None,
) -> QueuedRepair:
    return QueuedRepair(
        repair_id=i,
        artifact_id=i,
        artifact_path=path,
        repair_class="t",
        probe=probe,
        red_evidence="e",
        attempts=0,
        hard=False,
        priority_rank=2,
        action=action,
        kind="rule",
        world="dev",
    )


def _hook_qr(i: int, path: str) -> QueuedRepair:
    """A `kind='hook'` row with a battery — what the shadow lane acts on."""
    return replace(_qr(i, path), kind="hook", has_battery=True)


def test_extract_prescription_paths_catches_dot_prefixed_and_globs() -> None:
    # Run 19: the `\\b` form missed `.claude/...` (no word boundary before a
    # dot), so the ghost METHOD.md of repairs 77/171 was invisible.
    action = (
        "Add the gate to `.claude/skills/harden-skill/METHOD.md`, keep "
        "tooling/dry/check.sh working, glob docs/system/** and re-run "
        "tests/test_x.py. Mention .claude/skills/harden-skill/METHOD.md twice."
    )
    assert extract_prescription_paths(action) == (
        ".claude/skills/harden-skill/METHOD.md",
        "tooling/dry/check.sh",
        "docs/system/**",
        "tests/test_x.py",
    )
    assert extract_prescription_paths(None) == ()
    assert extract_prescription_paths("no paths here") == ()


def test_paths_report_states_existence_per_line(tmp_path: Path) -> None:
    (tmp_path / "tooling").mkdir()
    (tmp_path / "tooling/real.sh").write_text("x", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/a.md").write_text("x", encoding="utf-8")
    report = paths_report(
        "fix tooling/real.sh and tooling/ghost.sh; sweep docs/*.md", tmp_path
    )
    assert report is not None
    assert "tooling/real.sh — EXISTS" in report
    assert "tooling/ghost.sh — DOES NOT EXIST" in report
    assert "docs/*.md — EXISTS" in report  # glob with hits
    assert paths_report("prose without paths", tmp_path) is None


_GRANT_REGISTRY = {
    "tooling/dry": ("tool", "dev"),
    ".claude/rules/logging.md": ("rule", "dev"),
    ".claude/skills/dry": ("skill", "dev"),
}


def test_grant_roots_extends_the_lease_to_registered_open_door_artifacts() -> None:
    # Run 20 repair 19: `tooling/dry/check.sh` under a skill lease — the
    # fixer was fenced out of its own work order and burned both attempts.
    grants = grant_roots(
        "drop the report-only branch in tooling/dry/check.sh; keep the "
        "wording of .claude/rules/logging.md in sync; sweep tooling/dry/**",
        declared_path=".claude/skills/dry",
        registry=_GRANT_REGISTRY,
        doors=_ALL_OPEN,
    )
    assert grants == ("tooling/dry", ".claude/rules/logging.md")


def test_grant_roots_never_grants_unregistered_closed_or_already_leased() -> None:
    # Run 20 repair 232: docs/system/** is not estate — never granted.
    unregistered = grant_roots(
        "translate docs/system/apps/lab/cards.md into English",
        declared_path=".claude/skills/dry",
        registry=_GRANT_REGISTRY,
        doors=_ALL_OPEN,
    )
    closed_door = grant_roots(
        "fix tooling/dry/check.sh",
        declared_path="x.md",
        registry=_GRANT_REGISTRY,
        doors=_ALL_OPEN | {"door_tool": "closed"},
    )
    already_leased = grant_roots(
        "fix .claude/skills/dry/SKILL.md in place",
        declared_path=".claude/skills/dry",
        registry=_GRANT_REGISTRY,
        doors=_ALL_OPEN,
    )
    assert unregistered == ()
    assert closed_door == ()
    assert already_leased == ()


def test_parse_probe_tiers() -> None:
    fact = parse_probe("cmd: pytest -q")
    opinion = parse_probe("text: wording contradicts X")
    assert fact is not None and fact.tier == "fact"
    assert opinion is not None and opinion.tier == "model_opinion"
    assert parse_probe("just prose") is None
    assert parse_probe(None) is None


@pytest.mark.parametrize(
    ("a", "b", "want"),
    [
        (".claude/rules/x.md", ".claude/rules/x.md", True),
        (".claude/skills/dry", ".claude/skills/dry/SKILL.md", True),
        (".claude/rules/x.md", ".claude/rules/y.md", False),
        (".claude/skills/dry", ".claude/skills/dry-two", False),
    ],
)
def test_overlaps(a: str, b: str, want: bool) -> None:
    assert overlaps(a, b) is want


def test_split_ready_skips_unparseable_and_pathless() -> None:
    ready, skipped = split_ready(
        (_qr(1, "a.md"), _qr(2, None), _qr(3, "b.md", probe="prose")),
        doors=_ALL_OPEN,
    )
    assert [r.repair_id for r in ready] == [1]
    assert [s.repair.repair_id for s in skipped] == [2, 3]


def test_a_prescription_ordering_bot_code_edits_is_skipped_as_bot_code() -> None:
    # Run 16: estate-leased rows ordering apps/ file edits wall-blocked every
    # fixer. A CONCRETE bot file in the action = dev-cycle work; a rule that
    # merely CITES a bot directory (no file extension) stays launchable.
    bot = _qr(
        1,
        "r/logging.md",
        action="rename apps/potential/services/period_service.py:203 coke_finished",
    )
    libs_bot = _qr(2, "r/x.md", action="add the emit in libs/flows/topic_turns.py")
    citing = _qr(3, "r/y.md", action="the rule governs handlers under apps/ only")
    ready, skipped = split_ready((bot, libs_bot, citing), doors=_ALL_OPEN)
    assert [r.repair_id for r in ready] == [3]
    assert [(s.repair.repair_id, s.reason) for s in skipped] == [
        (1, "bot_code"),
        (2, "bot_code"),
    ]


def test_pick_next_ready_skips_a_conflicting_row_and_takes_the_next() -> None:
    pending = [frozenset({"a"}), frozenset({"a"}), frozenset({"b"})]

    assert pick_next_ready(pending, {"a"}) == 2
    assert pick_next_ready(pending, set()) == 0
    assert pick_next_ready(pending, {"a", "b"}) is None
    assert pick_next_ready([], set()) is None


def test_pick_next_ready_reads_nesting_as_a_conflict() -> None:
    # The lease unit is the artifact, so a file INSIDE a leased dir conflicts
    # with it (the `overlaps` predicate, reused unchanged).
    assert pick_next_ready([frozenset({"s/dry/SKILL.md"})], {"s/dry"}) is None


def test_conflict_paths_includes_the_grants() -> None:
    # Today's batching checked the DECLARED path only, so two repairs whose
    # GRANTS overlap could run concurrently — the rewrite closes that hole.
    repair = _qr(1, ".claude/skills/dry")

    assert conflict_paths(repair, ("tooling/dry",)) == frozenset(
        {".claude/skills/dry", "tooling/dry"}
    )


async def test_fetch_open_repairs_orders_by_priority(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.upsert_artifact(
        ArtifactSeed(path="x.md", world=World.DEV, kind=Kind.RULE)
    )
    r_plain = await store.insert_repair_seed(
        RepairSeed(
            seed_key="q-1",
            found_by=FoundBy.CHECKER,
            repair_class="t",
            red_evidence="e",
            status=RepairStatus.OPEN,
            artifact_path="x.md",
            probe="cmd: true",
            action="fix the thing",
        )
    )
    r_urgent = await store.insert_repair_seed(
        RepairSeed(
            seed_key="q-2",
            found_by=FoundBy.CHECKER,
            repair_class="t",
            red_evidence="e",
            status=RepairStatus.OPEN,
            artifact_path="x.md",
            probe="cmd: true",
            action="fix the thing",
            meta={"priority": "urgent", "hard": "true"},
        )
    )
    assert r_plain is not None and r_urgent is not None
    out = await fetch_open_repairs(selfheal_pool, limit=10)
    ids = [r.repair_id for r in out]
    assert ids.index(r_urgent) < ids.index(r_plain)
    urgent = next(r for r in out if r.repair_id == r_urgent)
    assert urgent.hard is True and urgent.priority_rank == 0
    assert urgent.artifact_path == "x.md"
    plain = next(r for r in out if r.repair_id == r_plain)
    assert plain.hard is False and plain.priority_rank == 2


async def test_fetch_artifact_registry_maps_path_to_kind_and_world(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.upsert_artifact(
        ArtifactSeed(path="tooling/dry", world=World.DEV, kind=Kind.TOOL)
    )

    registry = await fetch_artifact_registry(selfheal_pool)

    assert registry["tooling/dry"] == ("tool", "dev")


def _queued(
    repair_id: int,
    *,
    kind: str | None = "rule",
    world: str = "dev",
    has_battery: bool = False,
    probe: str = "cmd: true",
) -> QueuedRepair:
    return QueuedRepair(
        repair_id=repair_id,
        artifact_id=1,
        artifact_path="x.md",
        repair_class="t",
        probe=probe,
        red_evidence="e",
        attempts=0,
        hard=False,
        priority_rank=2,
        kind=kind,
        world=world,
        has_battery=has_battery,
    )


def test_hook_without_a_battery_is_skipped() -> None:
    """No battery => no judge => the hook's door is mechanically shut."""
    ready, skipped = split_ready(
        (_queued(1, kind="hook", has_battery=False),), doors=_ALL_OPEN
    )

    assert ready == ()
    assert [s.reason for s in skipped] == ["no_battery"]


def test_hook_with_a_battery_is_launchable() -> None:
    ready, skipped = split_ready(
        (_queued(1, kind="hook", has_battery=True),), doors=_ALL_OPEN
    )

    assert [r.repair_id for r in ready] == [1]
    assert skipped == ()


def test_closed_kind_door_skips_the_row() -> None:
    doors = _ALL_OPEN | {"door_rule": "closed"}

    ready, skipped = split_ready((_queued(1, kind="rule"),), doors=doors)

    assert ready == ()
    assert [s.reason for s in skipped] == ["door_closed"]


def test_prod_world_uses_the_brain_door() -> None:
    """A prod RULE rides the prod-brain door, not door_rule (plan C3)."""
    doors = _ALL_OPEN | {"door_brain": "closed"}

    ready, skipped = split_ready((_queued(1, kind="rule", world="prod"),), doors=doors)

    assert ready == ()
    assert [s.reason for s in skipped] == ["door_closed"]


def test_an_unknown_door_reads_as_closed() -> None:
    ready, skipped = split_ready((_queued(1, kind="rule"),), doors={})

    assert ready == ()
    assert [s.reason for s in skipped] == ["door_closed"]


@pytest.mark.parametrize(
    ("kind", "path", "want"),
    [
        ("skill", "/root/.claude/skills/x", True),
        ("skill", ".claude/skills/dry", False),
        ("memory", "/root/.claude/projects/p/memory/m.md", False),
        ("rule", ".claude/rules/x.md", False),
        ("package", "package:claude-code-cli", False),
        (None, None, False),
    ],
)
def test_is_home_skill_totality(kind: str | None, path: str | None, want: bool) -> None:
    assert is_home_skill(kind, path) is want


async def test_the_git_lane_no_longer_fetches_home_skill_rows(
    selfheal_pool: asyncpg.Pool,
) -> None:
    # A home skill's registry path is ABSOLUTE (seed_estate seeds the live
    # dir), so the git conveyor can neither lease nor land it. Before the
    # split the same row came back from fetch_open_repairs and burned both
    # attempts on `repair_fixer_made_no_commit`.
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.upsert_artifact(
        ArtifactSeed(
            path="/root/.claude/skills/probe-skill", world=World.DEV, kind=Kind.SKILL
        )
    )
    await store.upsert_artifact(
        ArtifactSeed(path=".claude/rules/logging.md", world=World.DEV, kind=Kind.RULE)
    )
    home_id = await store.insert_repair_seed(
        RepairSeed(
            seed_key="home-1",
            found_by=FoundBy.CHECKER,
            repair_class="skill_content_stale",
            red_evidence="e",
            status=RepairStatus.OPEN,
            artifact_path="/root/.claude/skills/probe-skill",
            probe="text: the claim matches the live truth",
            action="correct the stale claim",
        )
    )
    repo_id = await store.insert_repair_seed(
        RepairSeed(
            seed_key="repo-1",
            found_by=FoundBy.CHECKER,
            repair_class="naked_promise",
            red_evidence="e",
            status=RepairStatus.OPEN,
            artifact_path=".claude/rules/logging.md",
            probe="cmd: true",
            action="add the guard",
        )
    )
    assert home_id is not None and repo_id is not None

    git_lane = await fetch_open_repairs(selfheal_pool, limit=12)
    home_lane = await fetch_home_skill_repairs(selfheal_pool, limit=4)

    assert [r.repair_id for r in git_lane] == [repo_id]
    assert [r.repair_id for r in home_lane] == [home_id]
    assert home_lane[0].artifact_path == "/root/.claude/skills/probe-skill"
    assert home_lane[0].kind == "skill"
    assert home_lane[0].probe == "text: the claim matches the live truth"


def test_shape_failures_keep_their_own_reasons() -> None:
    ready, skipped = split_ready(
        (
            _queued(1, probe="nonsense"),
            QueuedRepair(
                repair_id=2,
                artifact_id=None,
                artifact_path=None,
                repair_class="t",
                probe="cmd: true",
                red_evidence="e",
                attempts=0,
                hard=False,
                priority_rank=2,
                kind="rule",
                world="dev",
                has_battery=False,
            ),
        ),
        doors=_ALL_OPEN,
    )

    assert ready == ()
    assert sorted(s.reason for s in skipped) == ["no_artifact", "unparseable_probe"]


async def test_a_queued_row_carries_its_stored_verdict_reason(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """A row demoted red in a PAST run carries its refusal into the next one."""
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.upsert_artifact(
        ArtifactSeed(path="x.md", world=World.DEV, kind=Kind.RULE)
    )
    repair_id = await store.insert_repair_seed(
        RepairSeed(
            seed_key="reason-1",
            found_by=FoundBy.CHECKER,
            repair_class="wording",
            red_evidence="e",
            status=RepairStatus.OPEN,
            artifact_path="x.md",
            probe="cmd: true",
            action="fix it",
        )
    )
    assert repair_id is not None
    await store.merge_repair_meta(repair_id, {"verdict_reason": "missing part 2"})

    (repair,) = await fetch_open_repairs(selfheal_pool, limit=4)

    assert repair.verdict_reason == "missing part 2"


# --- the shadow lane's lease and its live cap (selfheal-hook-shadow T12) -----


def test_a_shadow_lane_lease_covers_the_bundle_and_the_battery() -> None:
    """The lease must reach everything a shadow-lane fixer WRITES, or it is
    fenced out of its own work order (the run-20 lesson): the candidate bundle
    and the ONE battery the manifest maps that hook to."""
    roots = shadow_lease_roots(".claude/hooks/x.sh", "battery-c.sh")

    assert roots == (
        ".claude/hooks/shadows/x",
        "tooling/selfheal/batteries/battery-c.sh",
    )


def test_a_shadow_lease_without_a_battery_still_grants_the_bundle() -> None:
    """A hook the manifest maps to nothing still gets its bundle — the battery
    arm is derived, so its absence narrows the lease instead of erasing it."""
    assert shadow_lease_roots(".claude/hooks/x.sh", None) == (
        ".claude/hooks/shadows/x",
    )


def test_two_hook_repairs_sharing_a_battery_never_run_together() -> None:
    """battery-c alone covers eight hooks, so this is the common case, not an
    edge: two rows whose leases overlap on that one file must serialize."""
    first = conflict_paths(
        _hook_qr(1, ".claude/hooks/a.sh"),
        shadow_lease_roots(".claude/hooks/a.sh", "battery-c.sh"),
    )
    second = conflict_paths(
        _hook_qr(2, ".claude/hooks/b.sh"),
        shadow_lease_roots(".claude/hooks/b.sh", "battery-c.sh"),
    )

    assert pick_next_ready([second], first) is None
    # ...while a row on a DIFFERENT battery is free to run beside it
    third = conflict_paths(
        _hook_qr(3, ".claude/hooks/c.sh"),
        shadow_lease_roots(".claude/hooks/c.sh", "battery-gates.sh"),
    )
    assert pick_next_ready([third], first) == 0


def test_a_fifth_shadow_is_skipped_with_a_named_reason() -> None:
    """Design §4.7 caps live shadows at four. The fifth waits its turn with a
    reason of its own — a silent skip would read as a broken row."""
    hook = _hook_qr(1, ".claude/hooks/a.sh")
    other = _qr(2, "art/x.md")

    ready, skipped = split_ready(
        (hook, other),
        doors=_ALL_OPEN,
        live_shadows=4,
        shadow_hooks=frozenset({".claude/hooks/a.sh"}),
        shadow_cap=4,
    )

    assert [s.reason for s in skipped] == ["shadow_cap"]
    assert [r.repair_id for r in ready] == [2]


def test_the_cap_does_not_touch_a_shadow_false_hook() -> None:
    """C2: a hook off the lane installs no bundle, so the live-shadow count
    has nothing to say about it."""
    hook = _hook_qr(1, ".claude/hooks/a.sh")

    ready, skipped = split_ready(
        (hook,),
        doors=_ALL_OPEN,
        live_shadows=99,
        shadow_hooks=frozenset(),
        shadow_cap=4,
    )

    assert (len(ready), len(skipped)) == (1, 0)


def test_the_cap_defaults_leave_every_existing_caller_untouched() -> None:
    """The four new keyword arguments default to a cap of zero shadows, so
    every call site that knows nothing about the ladder behaves as before."""
    hook = _hook_qr(1, ".claude/hooks/a.sh")

    ready, skipped = split_ready((hook,), doors=_ALL_OPEN)

    assert (len(ready), len(skipped)) == (1, 0)


def _part(repair_id: int, after: int | None) -> QueuedRepair:
    return QueuedRepair(
        repair_id=repair_id,
        artifact_id=1,
        artifact_path=".claude/hooks/dev-ledger-gate.sh",
        repair_class="retro_split",
        probe="cmd: true",
        red_evidence="e",
        attempts=0,
        hard=False,
        priority_rank=2,
        kind="hook",
        world="dev",
        has_battery=True,
        after=after,
    )


def test_a_part_waits_until_its_predecessor_has_landed() -> None:
    """Run 81, live: repair 1002's own order began "Part 2 of 2 — the coverage
    half, executable after the resolution part lands", its predecessor 1001
    had just been shelved, and the queue launched it anyway. The battery
    answered "no candidate bundle for .claude/hooks/dev-ledger-gate.sh" — it
    was asked to cover behaviour that did not exist — and both attempts died
    there, so the parent ended with BOTH halves shelved, the very outcome
    splitting exists to prevent.

    Four of six orchestrators surveyed (Airflow's upstream_failed, GitHub
    Actions' skip, Dagster, Argo's `depends` default) refuse to start a
    dependent whose predecessor failed; Prefect blocks it. None attempt it.
    """
    ready, skipped = split_ready(
        (_part(1002, after=1001),),
        doors={"door_hook": "open"},
        predecessor_status={1001: "waiting"},
    )

    assert ready == ()
    assert [s.reason for s in skipped] == ["awaiting_predecessor"]


def test_a_part_launches_once_its_predecessor_landed() -> None:
    """`fixed` and `shadowing` both count as landed: a candidate riding the
    shadow ladder IS in the tree, which is what the next part builds on."""
    for landed in ("fixed", "shadowing"):
        ready, skipped = split_ready(
            (_part(1002, after=1001),),
            doors={"door_hook": "open"},
            predecessor_status={1001: landed},
        )
        assert [r.repair_id for r in ready] == [1002], landed
        assert skipped == ()


def test_a_part_with_no_predecessor_is_unaffected() -> None:
    """Every row that names nobody behaves exactly as it did before."""
    ready, _ = split_ready((_part(999, after=None),), doors={"door_hook": "open"})
    assert [r.repair_id for r in ready] == [999]


def test_a_probe_that_walks_into_the_main_checkout_never_launches() -> None:
    """Admission control, Kubernetes-style: reject before it is persisted.

    A fixer works in its OWN worktree so its mess never touches the shared
    tree. A probe that begins `cd /root/clinic-bot` walks straight back out
    of that worktree and judges the MAIN checkout, where the fix does not
    exist — Bazel lists absolute host paths among the classic sources of
    non-hermeticity for exactly this reason. Every such row is unwinnable by
    construction, and the machine proved it the hard way: 15 rows have ever
    carried one, they burned two attempts each across runs 89-92, and NOT ONE
    of them ever landed green.

    Narrow ON PURPOSE — only the repo checkout. Probes for the home lane
    legitimately name `/root/.claude/skills/...`, several have landed green,
    and a blanket ban on absolute paths would have refused those.
    """
    walks_out = _qr(1, "x.md", probe="cmd: cd /root/clinic-bot && pytest -q")
    home_lane = _qr(
        2, "x.md", probe="text: /root/.claude/skills/foo carries a passport"
    )

    ready, skipped = split_ready((walks_out, home_lane), doors=_ALL_OPEN)

    assert [r.repair_id for r in ready] == [2], "the home lane keeps its paths"
    assert [(s.repair.repair_id, s.reason) for s in skipped] == [
        (1, "probe_not_hermetic")
    ]


def test_a_probe_the_shell_cannot_even_parse_never_launches() -> None:
    """The honest half of "the probe must work": a syntax check.

    It cannot be more than that. A probe is SUPPOSED to be red before the fix
    — that is the fail-to-pass contract — so a non-zero exit proves nothing
    about the probe's health. An unclosed quote does.
    """
    broken = _qr(3, "x.md", probe="cmd: python3 -c \"print('unclosed && pytest -q")

    ready, skipped = split_ready((broken,), doors=_ALL_OPEN)

    assert ready == ()
    assert [s.reason for s in skipped] == ["probe_unrunnable"]


def test_a_third_generation_part_goes_to_the_shelf_instead_of_the_queue() -> None:
    """The dead-letter rule (SQS `maxReceiveCount`): stop redelivering a
    message that keeps failing, and set it aside to be looked at.

    Run 92 worked ONE order six times over — 1160 -> 1179 -> 1180 -> 1182 ->
    1183 -> 1186 — each generation inheriting the same unwinnable probe and
    splitting again. The queue read was what used to cap this at one
    generation per week; once the loop began re-reading, the whole family ran
    in a single afternoon.

    The threshold is THREE, and it was not guessed: replaying every salvage
    chain in the DB, depth 2 holds the only green this machine has ever
    produced from a salvage (repair 1163, commit fbdd25aa4), and no depth of
    3 or deeper has ever produced one. A shelf at 2 would have refused the
    single winner.
    """
    second = replace(_qr(4, "x.md"), salvage_depth=2)
    third = replace(_qr(5, "x.md"), salvage_depth=3)

    ready, skipped = split_ready((second, third), doors=_ALL_OPEN)

    assert [r.repair_id for r in ready] == [4], "depth 2 still gets its turn"
    assert [(s.repair.repair_id, s.reason) for s in skipped] == [
        (5, "salvage_exhausted")
    ]


async def _repo_knowledge_row(
    pool: asyncpg.Pool, *, repair_class: str, seed_key: str
) -> int:
    """A repo knowledge skill with one open repair of the given class."""
    await run_selfheal_migrations(pool)
    store = SelfhealStore(pool)
    await store.upsert_artifact(
        ArtifactSeed(
            path=".claude/skills/writing-python",
            world=World.DEV,
            kind=Kind.SKILL,
            category="knowledge",
        )
    )
    rid = await store.insert_repair_seed(
        RepairSeed(
            seed_key=seed_key,
            found_by=FoundBy.CHECKER,
            repair_class=repair_class,
            red_evidence="e",
            status=RepairStatus.OPEN,
            artifact_path=".claude/skills/writing-python",
            probe="text: the claim matches the live truth",
            action="audit it",
        )
    )
    assert rid is not None
    return rid


async def test_the_audit_lane_takes_a_repo_knowledge_passport_row(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """C7/A1.3: a passport audit is READ-ONLY and completes with a DB stamp
    the CONDUCTOR writes. A git-lane fixer has no DB rights (the C2 split), so
    a repo knowledge skill's passport row is un-completable in the git lane."""
    rid = await _repo_knowledge_row(
        selfheal_pool, repair_class="passport_missing", seed_key="repo-knowledge-1"
    )

    home_lane = await fetch_home_skill_repairs(selfheal_pool, limit=10)

    assert [r.artifact_path for r in home_lane] == [".claude/skills/writing-python"]
    assert [r.repair_id for r in home_lane] == [rid]
    assert await fetch_open_repairs(selfheal_pool, limit=10) == ()


async def test_a_repo_knowledge_content_fix_stays_in_the_git_lane(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """Its CONTENT fixes are COMMITS, which the git lane does well — only the
    read-only audit moves."""
    rid = await _repo_knowledge_row(
        selfheal_pool, repair_class="skill_content_stale", seed_key="repo-knowledge-2"
    )

    assert [r.repair_id for r in await fetch_open_repairs(selfheal_pool, limit=10)] == [
        rid
    ]
    assert await fetch_home_skill_repairs(selfheal_pool, limit=10) == ()


async def test_every_open_row_lands_in_exactly_one_lane(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """The two reads are one predicate and its negation — a row that fell into
    both would be worked twice, and one that fell into neither would never be
    worked at all. The plan named a string-comparison guard for this; the
    behaviour is what actually matters, so it is asserted directly.
    """
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    for path, kind, category in (
        ("/root/.claude/skills/probe-skill", Kind.SKILL, "knowledge"),
        (".claude/skills/writing-python", Kind.SKILL, "knowledge"),
        (".claude/skills/webapp-lint", Kind.SKILL, "utility"),
        (".claude/rules/logging.md", Kind.RULE, None),
    ):
        await store.upsert_artifact(
            ArtifactSeed(
                path=path, world=World.DEV, kind=kind, category=category
            )
        )
    expected: set[int] = set()
    for index, (path, repair_class) in enumerate(
        (
            ("/root/.claude/skills/probe-skill", "passport_missing"),
            ("/root/.claude/skills/probe-skill", "skill_content_stale"),
            (".claude/skills/writing-python", "passport_missing"),
            (".claude/skills/writing-python", "rot_ttl_expired"),
            (".claude/skills/writing-python", "skill_content_stale"),
            (".claude/skills/webapp-lint", "passport_missing"),
            (".claude/rules/logging.md", "naked_promise"),
        )
    ):
        rid = await store.insert_repair_seed(
            RepairSeed(
                seed_key=f"lane-{index}",
                found_by=FoundBy.CHECKER,
                repair_class=repair_class,
                red_evidence="e",
                status=RepairStatus.OPEN,
                artifact_path=path,
                probe="cmd: true",
                action="do it",
            )
        )
        assert rid is not None
        expected.add(rid)

    git = {r.repair_id for r in await fetch_open_repairs(selfheal_pool, limit=50)}
    audit = {
        r.repair_id for r in await fetch_home_skill_repairs(selfheal_pool, limit=50)
    }

    assert git | audit == expected, "a row in neither lane is never worked"
    assert git & audit == set(), "a row in both lanes is worked twice"
    # A utility skill's passport row is NOT audit work — its regime is A5+f10.
    assert len(audit) == 4
