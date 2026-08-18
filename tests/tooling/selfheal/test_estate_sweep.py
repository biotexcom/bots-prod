"""The registry's SWEEP phase: a row whose artifact is gone stops being live.

The registry only ever grew. `seed_estate` is a MARK phase — it walks the
estate and upserts what it finds — and nothing ever swept what it did not.
Three skills deleted on 2026-07-21 (`9f33d6381`, "dissolve doc skills into
harden templates") were still registered a month later, so every run rot-
checked, warned about, and reserved budget for artifacts that do not exist.

Shape borrowed from two places that solved this before us:

  * container-registry GC is mark-and-sweep, and its own docs warn that
    sweeping while the world writes "leads to a corrupted image" — so a single
    absence is never treated as proof;
  * Kubernetes does not delete an object outright either: it stamps
    `deletionTimestamp` and "the object remains visible through the API until
    the deletion process is complete".

So: first miss MARKS (`meta.missing_since`), a second consecutive miss
INVALIDATES (`invalid_at`, the column every live query already filters on),
and a row that reappears is forgiven. Nothing is ever deleted.
"""

from __future__ import annotations

import asyncpg

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.model import Kind, World
from tooling.selfheal.seed_estate import orphan_parts, sweep_vanished
from tooling.selfheal.store import ArtifactSeed, SelfhealStore


async def _seed(pool: asyncpg.Pool, path: str, kind: Kind = Kind.SKILL) -> None:
    await SelfhealStore(pool).upsert_artifact(
        ArtifactSeed(path=path, world=World.DEV, kind=kind)
    )


async def _row(pool: asyncpg.Pool, path: str) -> asyncpg.Record:
    row = await pool.fetchrow(
        "SELECT invalid_at, meta FROM artifacts WHERE path = $1", path
    )
    assert row is not None
    return row


async def test_one_absence_only_marks_it_never_invalidates(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """A file missing ONCE is not proof it is gone.

    The estate is scanned while sessions branch, stage and move files. The
    registry GC that deletes on first miss is the one that corrupts itself.
    """
    await run_selfheal_migrations(selfheal_pool)
    await _seed(selfheal_pool, ".claude/skills/still-here")

    swept = await sweep_vanished(selfheal_pool, present={".claude/skills/other"})

    row = await _row(selfheal_pool, ".claude/skills/still-here")
    assert swept == 0, "nothing is retired on the first miss"
    assert row["invalid_at"] is None
    assert row["meta"]["missing_since"], "but the absence IS recorded"


async def test_a_second_consecutive_absence_retires_the_row(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """Twice in a row is the evidence. `invalid_at` is what every live query
    already filters on, so the row stops being checked without being erased —
    the history stays readable."""
    await run_selfheal_migrations(selfheal_pool)
    await _seed(selfheal_pool, ".claude/skills/dev-ai-brain")

    first = await sweep_vanished(selfheal_pool, present=set())
    second = await sweep_vanished(selfheal_pool, present=set())

    row = await _row(selfheal_pool, ".claude/skills/dev-ai-brain")
    assert (first, second) == (0, 1)
    assert row["invalid_at"] is not None


async def test_a_reappearing_artifact_is_forgiven(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """The mark is not a sentence. A file back on the tree clears its strike,
    so a branch checkout mid-scan cannot retire a live artifact two weeks
    later."""
    await run_selfheal_migrations(selfheal_pool)
    await _seed(selfheal_pool, ".claude/skills/flaky")

    await sweep_vanished(selfheal_pool, present=set())
    await sweep_vanished(selfheal_pool, present={".claude/skills/flaky"})
    swept = await sweep_vanished(selfheal_pool, present=set())

    row = await _row(selfheal_pool, ".claude/skills/flaky")
    assert swept == 0, "the strike was cleared, so this is a FIRST miss again"
    assert row["invalid_at"] is None


async def test_virtual_rows_are_never_swept(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """A `package:` row has no file by construction, and `memory` is the
    owner's own estate behind a closed door. Sweeping either would retire the
    whole package registry on the first run — the naive filesystem check
    flagged 13 of them against 4 real ghosts."""
    await run_selfheal_migrations(selfheal_pool)
    await _seed(selfheal_pool, "package:context7@marketplace", kind=Kind.PACKAGE)
    await _seed(selfheal_pool, "/root/.claude/memory/x.md", kind=Kind.MEMORY)

    await sweep_vanished(selfheal_pool, present=set())
    swept = await sweep_vanished(selfheal_pool, present=set())

    assert swept == 0
    for path in ("package:context7@marketplace", "/root/.claude/memory/x.md"):
        assert (await _row(selfheal_pool, path))["invalid_at"] is None


async def _seed_head_and_part(pool: asyncpg.Pool) -> tuple[int, int]:
    store = SelfhealStore(pool)
    head = await store.upsert_artifact(
        ArtifactSeed(path=".claude/skills/x", world=World.DEV, kind=Kind.SKILL)
    )
    part = await store.upsert_artifact(
        ArtifactSeed(
            path=".claude/skills/x/p.md",
            world=World.DEV,
            kind=Kind.SKILL,
            parent_path=".claude/skills/x",
        )
    )
    return head, part


async def test_retiring_a_head_invalidates_its_parts(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """A3.2's cascade, and the reason it is NOT an ON DELETE CASCADE FK: no
    registry row is ever DELETEd, so the FK would read as done and never fire.

    Without it a deleted skill leaves its parts live — rot-checked and
    budget-reserved forever, which is the exact defect the sweep was built for.
    """
    await run_selfheal_migrations(selfheal_pool)
    _, part = await _seed_head_and_part(selfheal_pool)

    # The part stays PRESENT throughout — otherwise it would retire on its own
    # two strikes and this test would pass with no cascade at all (measured:
    # with `present=set()` it is green against the unfixed code).
    present = {".claude/skills/x/p.md"}
    await sweep_vanished(selfheal_pool, present=present)  # first miss = a strike
    await sweep_vanished(selfheal_pool, present=present)  # second = retirement

    assert (
        await selfheal_pool.fetchval(
            "SELECT invalid_at FROM artifacts WHERE id = $1", part
        )
        is not None
    ), "a live part under a retired head — the invariant the cascade exists for"


async def test_orphan_parts_detaches_without_invalidating(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """Kubernetes' orphan option: the head is SUPERSEDED, not retired, so its
    parts live on and f7b re-parents them under the new head."""
    await run_selfheal_migrations(selfheal_pool)
    head, part = await _seed_head_and_part(selfheal_pool)

    detached = await orphan_parts(selfheal_pool, head)

    row = await selfheal_pool.fetchrow(
        "SELECT parent_id, invalid_at FROM artifacts WHERE id = $1", part
    )
    assert row is not None
    assert detached == 1
    assert row["parent_id"] is None
    assert row["invalid_at"] is None
