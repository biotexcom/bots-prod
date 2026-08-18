"""Queue read side + D22 batching.

Leases: an OPEN row per artifact; two overlapping paths never run
concurrently (M2/M4). Reads query the pool directly; every WRITE stays in
SelfhealStore (the sanitize choke point, D29-C2).
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Literal

import asyncpg

from tooling.selfheal.engine.interlocks import door_key_for

_PRIORITY_RANK = {"urgent": 0, "quick": 1}

#: A prescription ordering edits to a CONCRETE bot-code file (run 16: six
#: shards ordered apps/ renames under an estate lease — every fixer was
#: wall-blocked by the write gate and burned attempts committing nothing).
#: The machine's remit is the estate; bot code belongs to the dev cycle.
#: Extension required so a rule merely CITING a bot directory does not match.
_BOT_CODE_RE = re.compile(r"\b(?:apps|libs|webapp)/[^\s`'\"]+\.\w+")

#: Repo-relative paths a prescription NAMES. Lookbehind, never `\b`: a word
#: boundary does not exist between a space and the leading dot of
#: `.claude/...` (dry-run 2026-08-04 — the ghost METHOD.md of repairs 77/171
#: was invisible to the `\b` form).
_PRESCRIPTION_PATH_RE = re.compile(
    r"(?<![\w/])(?:\.claude|tooling|tests|docs|apps|libs|webapp|ai|db|scripts)"
    r"/[\w./*-]+"
)


def extract_prescription_paths(action: str | None) -> tuple[str, ...]:
    """Unique repo-relative paths the prescription names, in order."""
    if not action:
        return ()
    seen: list[str] = []
    for match in _PRESCRIPTION_PATH_RE.findall(action):
        token = match.rstrip(".,;:)»'\"")
        if token and token not in seen:
            seen.append(token)
    return tuple(seen)


def paths_report(action: str | None, root: Path) -> str | None:
    """One line per named path: EXISTS or DOES NOT EXIST on the given tree.

    Run 19 grew both defect classes this cures: a prescription naming a
    nonexistent file burned two attempts (repair 77), and the tool-less
    verifier rejected a TRUE citation of an existing guard because it cannot
    stat the tree (repair 90). The conductor computes this fact sheet ONCE on
    the pre-fix tree; the fixer and the verifier both read the same lines. A
    missing path is REPORTED, never auto-parked — the prescription may
    legitimately order that file to be CREATED.
    """
    tokens = extract_prescription_paths(action)
    if not tokens:
        return None
    lines = []
    for token in tokens:
        if "*" in token:
            exists = any(root.glob(token.rstrip("/")))
        else:
            exists = (root / token).exists()
        lines.append(f"{token} — {'EXISTS' if exists else 'DOES NOT EXIST'}")
    return "\n".join(lines)


_FETCH_REGISTRY = "SELECT path, kind, world FROM artifacts"


async def fetch_artifact_registry(
    pool: asyncpg.Pool,
) -> dict[str, tuple[str | None, str | None]]:
    """The estate registry as {path: (kind, world)} — one read per run."""
    rows = await pool.fetch(_FETCH_REGISTRY)
    return {row["path"]: (row["kind"], row["world"]) for row in rows}


def grant_roots(
    action: str | None,
    *,
    declared_path: str,
    registry: Mapping[str, tuple[str | None, str | None]],
    doors: Mapping[str, str],
) -> tuple[str, ...]:
    """Registered open-door artifacts the prescription names beyond the lease.

    Run 20: repairs 19 and 232 each ordered edits OUTSIDE the declared
    artifact (`tooling/dry/check.sh` under a skill lease; `docs/system/**`
    under a skill lease) — the fixer was fenced out by its own lease and
    burned both attempts shipping only what it could reach. The lease now
    extends to every prescription path that resolves INSIDE a REGISTERED
    artifact whose door is OPEN. The grant unit is the whole artifact — the
    door governs the artifact, never a single file. An unregistered path
    (e.g. `docs/system/**`) is still never granted: not estate, not the
    machine's to edit.
    """
    grants: list[str] = []
    for token in extract_prescription_paths(action):
        bare = token.split("*", 1)[0].rstrip("/")
        candidates = [
            art for art in registry if bare == art or bare.startswith(art + "/")
        ]
        if not candidates:
            continue
        art = max(candidates, key=len)  # the most specific registered unit
        kind, world = registry[art]
        key = door_key_for(kind, world)
        if key is None or doors.get(key) != "open":
            continue
        if overlaps(art, declared_path):
            continue  # already inside the lease
        if art not in grants:
            grants.append(art)
    return tuple(grants)


#: The estate that lives OUTSIDE the repository: `seed_estate.py` registers a
#: global skill under the ABSOLUTE path of its live directory, so no
#: repo-relative lease, diff-scope check or cherry-pick can carry it. Such a
#: row belongs to the home lane (file backups + a DB stamp), never to the git
#: one, which burned both attempts on `repair_fixer_made_no_commit`.
#: ONE fragment spliced into BOTH reads, so the two can never drift apart; a
#: module constant, never user input, so there is no interpolation surface.
#: COALESCE keeps an artifact-less row (LEFT JOIN → NULL kind) in the git
#: lane, where its `no_artifact` skip is still counted.
#: The repair classes a passport AUDIT completes — read-only work whose
#: success is a DB stamp the CONDUCTOR writes. Owned here, next to the lane
#: predicate that reads it, so ONE module holds the vocabulary;
#: `home_estate.is_passport_audit` stays the in-memory ask.
PASSPORT_CLASSES: frozenset[str] = frozenset({"rot_ttl_expired", "passport_missing"})

#: A1.3/C7 — the audit lane is no longer address-based. A home skill rides it
#: whole (absolute path); a REPO knowledge skill rides it for its PASSPORT
#: rows only. Its CONTENT fixes are commits, which the git lane does well —
#: while a git-lane fixer has no DB rights (the C2 split), so a passport row
#: would be un-completable there. `$2` is the passport-class array.
_HOME_SKILL_SQL = (
    "COALESCE(a.kind = 'skill' AND (a.path LIKE '/%' OR "
    "(a.category = 'knowledge' AND r.repair_class = ANY($2::text[]))), FALSE)"
)

_SELECT_QUEUE = """\
SELECT r.id, r.artifact_id, a.path AS artifact_path, r.repair_class,
       r.probe, r.red_evidence, r.action, r.attempts, r.meta,
       a.kind, a.world, a.has_battery
FROM repairs r LEFT JOIN artifacts a ON a.id = r.artifact_id
WHERE r.status = 'open' AND {predicate}
ORDER BY CASE r.meta ->> 'priority' WHEN 'urgent' THEN 0
         WHEN 'quick' THEN 1 ELSE 2 END, r.found_at
LIMIT $1
"""

_FETCH_OPEN = _SELECT_QUEUE.format(predicate=f"NOT {_HOME_SKILL_SQL}")
_FETCH_HOME = _SELECT_QUEUE.format(predicate=_HOME_SKILL_SQL)


def is_home_skill(kind: str | None, path: str | None) -> bool:
    """True for a skill whose registry path is absolute — the home estate.

    The in-memory twin of `_HOME_SKILL_SQL` (the checker and the lane ask it
    here, the two queue reads ask it in SQL). Memory files are absolute too,
    but `kind='memory'` keeps them out — and `door_memory` is closed anyway.
    """
    return kind == "skill" and path is not None and path.startswith("/")


@dataclass(frozen=True, slots=True)
class QueuedRepair:
    """One open repair row as the conductor plans it."""

    repair_id: int
    artifact_id: int | None
    artifact_path: str | None
    repair_class: str | None
    probe: str | None
    red_evidence: str | None
    attempts: int
    hard: bool
    priority_rank: int
    #: The PRESCRIPTION — what to do about it. Rides into the fixer's work
    #: order AND the verifier's verdict bar (runs 11-13: fixers kept doing
    #: half of multi-part tasks they had never even been shown).
    action: str | None = None
    #: The artifact's class and world decide WHICH door gates this row, and
    #: a hook with no battery has no judge, so it is not launchable at all.
    kind: str | None = None
    world: str | None = None
    has_battery: bool = False
    #: The verifier's LAST refusal, from `meta->>'verdict_reason'`. A row
    #: demoted red in a past run carries it into the next run's attempt, so
    #: the fixer is told what was missing rather than repeating itself
    #: (design ee25a8030 §4.10). The failed DIFF is deliberately never carried.
    verdict_reason: str | None = None
    #: The repair this one is a continuation of, from `meta->>'after'`. A
    #: split's parts are ordered — part 2 covers what part 1 builds — and this
    #: is the whole representation of that: one field naming one predecessor,
    #: which is what every orchestrator surveyed reduces to for a linear
    #: chain. None for every row that stands alone.
    after: int | None = None
    #: How many salvages deep this row is, from `meta->>'salvage_depth'`. A
    #: row nobody salvaged is 0; the first crop of unmet parts is 1, a part
    #: salvaged out of THOSE is 2, and so on. It is the dead-letter counter
    #: (SQS `maxReceiveCount`): the machine may rework an order a bounded
    #: number of times before setting it aside for a human, or it works one
    #: unwinnable order until the run's caps stop it.
    salvage_depth: int = 0


#: Why a queued row was passed over. Counted and logged PER REASON — run 3's
#: twelve skips were all reported as "unparseable probe" and two of them
#: were not.
SkipReason = Literal[
    "no_artifact",
    "bot_code",
    "unparseable_probe",
    "door_closed",
    "no_battery",
    #: Four shadows already ride; a fifth waits its turn (design §4.7). It is
    #: a NAMED reason because a silent skip reads as a broken row.
    "shadow_cap",
    #: This row continues another that has not landed. NOT a failure of this
    #: row and never counted as one — Airflow calls the same state
    #: `upstream_failed`, Argo `Omitted`, GitHub Actions a skip. Run 81 had no
    #: such state, so a blocked part burned both attempts proving it could not
    #: do work whose foundation was missing.
    "awaiting_predecessor",
    #: The probe walks out of the fixer's worktree into the main checkout,
    #: so it judges a tree the fix was never written to. Unwinnable by
    #: construction: 15 rows have carried one, none ever landed.
    "probe_not_hermetic",
    #: The shell cannot even parse the probe. Deliberately NOT "the probe
    #: exits non-zero" — a probe is supposed to be red before the fix.
    "probe_unrunnable",
    #: This order has already been reworked to the dead-letter depth. Set
    #: aside for a human instead of being redelivered forever.
    "salvage_exhausted",
]


@dataclass(frozen=True, slots=True)
class SkippedRepair:
    """One row the run did not launch, and the named reason it did not."""

    repair: QueuedRepair
    reason: SkipReason


@dataclass(frozen=True, slots=True)
class ProbeSpec:
    """A parsed probe: its evidence tier plus the bare command/description."""

    tier: Literal["fact", "model_opinion"]
    body: str


def parse_probe(probe: str | None) -> ProbeSpec | None:
    """Read the probe convention; None when the shape is unparseable."""
    if probe is None:
        return None
    if probe.startswith("cmd: "):
        return ProbeSpec(tier="fact", body=probe.removeprefix("cmd: ").strip())
    if probe.startswith("text: "):
        return ProbeSpec(
            tier="model_opinion", body=probe.removeprefix("text: ").strip()
        )
    return None


def _row_to_repair(row: asyncpg.Record) -> QueuedRepair:
    """One queue row → `QueuedRepair`; shared by both lanes' reads."""
    meta = row["meta"] or {}
    priority = meta.get("priority")
    return QueuedRepair(
        repair_id=row["id"],
        artifact_id=row["artifact_id"],
        artifact_path=row["artifact_path"],
        repair_class=row["repair_class"],
        probe=row["probe"],
        red_evidence=row["red_evidence"],
        action=row["action"],
        attempts=row["attempts"],
        # Tolerant read: producers have written both the string
        # "true" and a JSON boolean; either must count as hard.
        hard=str(meta.get("hard")).lower() == "true",
        priority_rank=(
            _PRIORITY_RANK.get(priority, 2) if isinstance(priority, str) else 2
        ),
        kind=row["kind"],
        world=row["world"],
        has_battery=bool(row["has_battery"]),
        verdict_reason=(
            reason.strip()
            if isinstance(reason := meta.get("verdict_reason"), str) and reason.strip()
            else None
        ),
        # Tolerant read, like `hard` above: a producer may write the id as a
        # number or as a string, and anything unreadable means "no
        # predecessor" rather than a row that can never launch.
        after=_as_repair_id(meta.get("after")),
        salvage_depth=_as_repair_id(meta.get("salvage_depth")) or 0,
    )


def _as_repair_id(value: object) -> int | None:
    """A meta value read as a repair id, or None when it is not one."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None


async def fetch_open_repairs(
    pool: asyncpg.Pool, *, limit: int
) -> tuple[QueuedRepair, ...]:
    """Read the open GIT-lane queue in D22 order (urgent, quick, then age)."""
    rows = await pool.fetch(_FETCH_OPEN, limit, sorted(PASSPORT_CLASSES))
    return tuple(_row_to_repair(row) for row in rows)


async def fetch_home_skill_repairs(
    pool: asyncpg.Pool, *, limit: int
) -> tuple[QueuedRepair, ...]:
    """Read the open AUDIT-lane queue — the same order, the other side."""
    rows = await pool.fetch(_FETCH_HOME, limit, sorted(PASSPORT_CLASSES))
    return tuple(_row_to_repair(row) for row in rows)


#: A predecessor in either of these states IS in the tree — `shadowing` is a
#: landed candidate riding the ladder, which is exactly what a follow-up part
#: builds on. Everything else (open, waiting, closed, reverted) is not.
_LANDED = frozenset({"fixed", "shadowing"})


def split_ready(
    repairs: tuple[QueuedRepair, ...],
    *,
    doors: Mapping[str, str],
    live_shadows: int = 0,
    shadow_hooks: frozenset[str] = frozenset(),
    shadow_cap: int = 0,
    predecessor_status: Mapping[int, str] = MappingProxyType({}),
) -> tuple[tuple[QueuedRepair, ...], tuple[SkippedRepair, ...]]:
    """Split into (launchable, skipped) — skipped carries WHY, per row.

    Launchable = shape (artifact + parseable probe) AND its kind-door open
    AND, for a hook, a battery to judge it by. The per-kind doors are an
    ADDITIONAL, narrower gate: the global `doors` breaker still
    short-circuits the whole loop before this is ever called.

    The three shadow arguments default to a cap of ZERO shadow hooks, so a
    caller that knows nothing about the ladder behaves exactly as before.
    """
    ready: list[QueuedRepair] = []
    skipped: list[SkippedRepair] = []
    for repair in repairs:
        reason = _skip_reason(
            repair,
            doors,
            live_shadows=live_shadows,
            shadow_hooks=shadow_hooks,
            shadow_cap=shadow_cap,
            predecessor_status=predecessor_status,
        )
        if reason is None:
            ready.append(repair)
        else:
            skipped.append(SkippedRepair(repair=repair, reason=reason))
    return tuple(ready), tuple(skipped)


#: The repo checkout a fixer must NEVER be sent back to. Narrow on purpose:
#: home-lane probes legitimately name `/root/.claude/skills/...` and several
#: have landed green, so a blanket ban on absolute paths would refuse real
#: work. What breaks the lane is specifically walking back into the SHARED
#: checkout, where the fix under judgement does not exist.
_MAIN_CHECKOUT = "/root/clinic-bot"

#: Rework this many times, then shelve. Not guessed: replaying every salvage
#: chain in the DB, depth 2 holds the only green ever produced from a salvage
#: (repair 1163 -> commit fbdd25aa4) and no deeper generation has produced
#: one. A threshold of 2 would have refused that single winner.
SALVAGE_DEAD_LETTER_DEPTH = 3


def probe_is_hermetic(probe: str | None) -> bool:
    """False when the probe walks back into the shared checkout.

    The fixer's worktree IS the thing being judged; a probe that `cd`s to the
    main checkout — or reads a file by its absolute path there — measures a
    tree the fix was never written to, and says "not done" about work that
    was done. Bazel names absolute host paths as a classic source of
    non-hermeticity for the same reason.
    """
    spec = parse_probe(probe)
    return spec is None or _MAIN_CHECKOUT not in spec.body


def probe_parses_as_shell(probe: str | None) -> bool:
    """False only when the shell cannot PARSE the command at all.

    Deliberately weaker than "the probe runs green": a registered probe is
    SUPPOSED to be red before its fix lands (the fail-to-pass contract), so a
    non-zero exit is not evidence of a broken probe. An unbalanced quote is.
    Text-tier probes are not shell and are never judged here.
    """
    spec = parse_probe(probe)
    if spec is None or spec.tier != "fact":
        return True
    return (
        subprocess.run(
            ["bash", "-n", "-c", spec.body], capture_output=True, check=False
        ).returncode
        == 0
    )


def _probe_reason(repair: QueuedRepair) -> SkipReason | None:
    """Everything wrong with the ORDER ITSELF, before any door is consulted.

    Split out of `_skip_reason` to keep that function under its complexity
    cap; the three checks belong together anyway — each rejects a row no
    fixer could ever satisfy, which is what admission control is for.
    """
    if parse_probe(repair.probe) is None:
        return "unparseable_probe"
    if not probe_is_hermetic(repair.probe):
        return "probe_not_hermetic"
    if not probe_parses_as_shell(repair.probe):
        return "probe_unrunnable"
    if repair.salvage_depth >= SALVAGE_DEAD_LETTER_DEPTH:
        return "salvage_exhausted"
    return None


def _skip_reason(
    repair: QueuedRepair,
    doors: Mapping[str, str],
    *,
    live_shadows: int = 0,
    shadow_hooks: frozenset[str] = frozenset(),
    shadow_cap: int = 0,
    predecessor_status: Mapping[int, str] = MappingProxyType({}),
) -> SkipReason | None:
    """The FIRST reason this row cannot launch; None when it can."""
    if repair.artifact_path is None:
        return "no_artifact"
    if repair.action is not None and _BOT_CODE_RE.search(repair.action):
        return "bot_code"
    if (probe_reason := _probe_reason(repair)) is not None:
        return probe_reason
    key = door_key_for(repair.kind, repair.world)
    # An unknown/missing key reads as CLOSED — fail-closed, never a pass.
    if key is None or doors.get(key) != "open":
        return "door_closed"
    if repair.kind == "hook" and not repair.has_battery:
        return "no_battery"
    if repair.artifact_path in shadow_hooks and live_shadows >= shadow_cap:
        return "shadow_cap"
    if repair.after is not None and predecessor_status.get(repair.after) not in _LANDED:
        # Strict by default, as every surveyed orchestrator is: an unknown
        # predecessor reads as not-landed, never as a pass.
        return "awaiting_predecessor"
    return None


def overlaps(a: str, b: str) -> bool:
    """True when two declared paths are the same file or nested."""
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def shadow_lease_roots(hook_path: str, battery_file: str | None) -> tuple[str, ...]:
    """What a SHADOW-lane hook repair writes, beyond its declared artifact.

    Two paths, both DERIVED — never env-supplied, which would let a caller
    widen its own lease: the candidate bundle named after the hook, and the
    ONE battery the manifest maps that hook to. They are spliced into
    `conflict_paths` AND into the worktree grants in lockstep, so the ready
    queue, the prompt line, the worktree marker and `validate_diff_scope`
    can never disagree about what this row may touch (the `grant_roots` law).
    """
    roots = [f".claude/hooks/shadows/{Path(hook_path).stem}"]
    return (*roots, *battery_lease_root(battery_file))


def governed_paths_of(hook_path: str) -> tuple[str, ...]:
    """The governed files a repair of `hook_path` may re-approve.

    Its own live hook and its candidate bundle — nothing else. Fed to
    `restamp_config_manifest` so the seal records what THIS repair changed and
    refuses to bless anything that merely happened to be in the tree (the
    TUF-delegation shape: authority bounded to declared paths).

    The bundle path is NOT decoration: `lib-config-sha.sh` builds the governed
    set with `find .claude/hooks -type f -name '*.sh'`, which recurses into
    `shadows/`, so a candidate bundle's scripts ARE stamped files. Omit it and
    a shadow-lane repair's own bundle reads as unowned drift, refusing the
    very re-stamp it just earned.
    """
    if not hook_path:
        return ()
    return (hook_path, f".claude/hooks/shadows/{Path(hook_path).stem}")


def battery_lease_root(battery_file: str | None) -> tuple[str, ...]:
    """The ONE battery the manifest pairs a hook with — its judge.

    Leased by EVERY hook repair, shadow lane or not. The manifest is the map
    from a hook to the battery that judges it; the `shadow` flag answers a
    different question (does this repair ship a candidate bundle). Tying the
    two together fenced shadow:false repairs out of their own work orders —
    runs 81 and 83 both refused repair 974 for writing the very battery its
    prescription called «inside this row's lease as the hook's own battery».

    DERIVED from the manifest, never env-supplied: a caller cannot widen its
    own lease by naming a different file.
    """
    return (f"tooling/selfheal/batteries/{battery_file}",) if battery_file else ()


def conflict_paths(repair: QueuedRepair, grants: tuple[str, ...]) -> frozenset[str]:
    """The declared path plus every prescription grant — the row's lease set.

    The grants belong in it: a repair may legitimately edit inside ANOTHER
    registered open-door artifact (`grant_roots`), and two rows whose grants
    overlap must no more run together than two rows on one artifact.
    """
    return frozenset({repair.artifact_path or "", *grants})


def pick_next_ready(
    pending: Sequence[frozenset[str]], in_flight: Iterable[str]
) -> int | None:
    """Index of the FIRST pending row conflicting with nothing in flight.

    Pure, so the whole scheduling decision is testable without a task group.
    FIRST, never any eligible row: the queue arrives in D22 order (urgent,
    quick, then age) and that order is a promise.
    """
    leased = tuple(in_flight)
    for index, row in enumerate(pending):
        if not any(overlaps(path, held) for path in row for held in leased):
            return index
    return None
