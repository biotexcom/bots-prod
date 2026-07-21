"""The selfheal DB write choke point (design D29-C2).

Every text value reaching the database passes `sanitize_for_db` HERE, so no
caller can forget it. The store RAISES asyncpg errors (callers own the
degrade policy — the `libs.llm.capture.repo` shape); the single exception is
the seed-idempotency duplicate, which is a normal rerun outcome, not a fault.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

import asyncpg

from tooling.selfheal.model import (
    FoundBy,
    Importance,
    Kind,
    Provenance,
    RepairStatus,
    RotSpeed,
    World,
)
from tooling.selfheal.sanitize import sanitize_for_db


@dataclass(frozen=True, slots=True)
class ArtifactSeed:
    """One estate artifact passport row, as the seeds produce it."""

    path: str
    world: World
    kind: Kind
    category: str | None = None
    subject: str | None = None
    rot_speed: RotSpeed | None = None
    verified_version: str | None = None
    verified_at: datetime | None = None
    has_guard: bool = False
    has_battery: bool = False
    importance: Importance = Importance.NORMAL
    meta: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RepairSeed:
    """One queued repair, keyed by `seed_key` for rerun-safe seeding."""

    seed_key: str
    found_by: FoundBy
    repair_class: str
    red_evidence: str
    status: RepairStatus
    provenance: Provenance = Provenance.OWN_SESSION
    artifact_path: str | None = None
    meta: dict[str, object] = field(default_factory=dict)


def _clean(value: str | None) -> str | None:
    return None if value is None else sanitize_for_db(value)


def _clean_meta(meta: dict[str, object]) -> dict[str, object]:
    """Sanitize string values one level deep (nested blobs are not seeded)."""
    return {
        key: sanitize_for_db(value) if isinstance(value, str) else value
        for key, value in meta.items()
    }


_UPSERT_ARTIFACT = """\
INSERT INTO artifacts (
    path, world, kind, category, subject, rot_speed, verified_version,
    verified_at, has_guard, has_battery, importance, meta
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
ON CONFLICT (path) WHERE invalid_at IS NULL DO UPDATE SET
    world = EXCLUDED.world,
    kind = EXCLUDED.kind,
    category = EXCLUDED.category,
    subject = EXCLUDED.subject,
    rot_speed = EXCLUDED.rot_speed,
    verified_version = EXCLUDED.verified_version,
    verified_at = EXCLUDED.verified_at,
    has_guard = EXCLUDED.has_guard,
    has_battery = EXCLUDED.has_battery,
    importance = EXCLUDED.importance,
    meta = EXCLUDED.meta
RETURNING id
"""

_INSERT_REPAIR = """\
INSERT INTO repairs (
    artifact_id, found_by, repair_class, provenance, red_evidence, status, meta
) VALUES ($1, $2, $3, $4, $5, $6, $7)
RETURNING id
"""


class SelfhealStore:
    """Writes to the selfheal DB; the only module that INSERTs into it."""

    __slots__ = ("_pool",)

    _pool: asyncpg.Pool

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def upsert_artifact(self, seed: ArtifactSeed) -> int:
        """Insert or refresh the passport, preserving usage counters."""
        artifact_id: int = await self._pool.fetchval(
            _UPSERT_ARTIFACT,
            sanitize_for_db(seed.path),
            seed.world.value,
            seed.kind.value,
            _clean(seed.category),
            _clean(seed.subject),
            None if seed.rot_speed is None else seed.rot_speed.value,
            _clean(seed.verified_version),
            seed.verified_at,
            seed.has_guard,
            seed.has_battery,
            seed.importance.value,
            _clean_meta(seed.meta),
        )
        return artifact_id

    async def insert_repair_seed(self, seed: RepairSeed) -> int | None:
        """Insert a queued repair; None when its seed_key already exists."""
        meta: dict[str, object] = dict(seed.meta) | {"seed_key": seed.seed_key}
        artifact_id: int | None = None
        if seed.artifact_path is not None:
            artifact_id = await self._pool.fetchval(
                "SELECT id FROM artifacts WHERE path = $1 AND invalid_at IS NULL",
                sanitize_for_db(seed.artifact_path),
            )
            if artifact_id is None:
                meta["unresolved_path"] = seed.artifact_path
        try:
            repair_id: int = await self._pool.fetchval(
                _INSERT_REPAIR,
                artifact_id,
                seed.found_by.value,
                sanitize_for_db(seed.repair_class),
                seed.provenance.value,
                sanitize_for_db(seed.red_evidence),
                seed.status.value,
                _clean_meta(meta),
            )
        except asyncpg.UniqueViolationError:
            return None
        return repair_id

    async def insert_metric(
        self,
        *,
        scope: str,
        name: str,
        value: float | None,
        recorded_at: datetime,
        meta: dict[str, object],
    ) -> None:
        """Record one metric point (UTC `recorded_at`, design D25)."""
        await self._pool.execute(
            "INSERT INTO metrics (recorded_at, scope, name, value, meta) "
            "VALUES ($1, $2, $3, $4, $5)",
            recorded_at,
            sanitize_for_db(scope),
            sanitize_for_db(name),
            value,
            _clean_meta(meta),
        )

    async def delete_metrics_by_source(self, source: str) -> int:
        """Drop every metric row carrying `meta->>'source' = source`."""
        status = await self._pool.execute(
            "DELETE FROM metrics WHERE meta ->> 'source' = $1",
            sanitize_for_db(source),
        )
        return int(status.split()[-1])

    async def set_state(
        self, key: str, value: str, *, reason: str, changed_by: str
    ) -> None:
        """Upsert one machine-state row (doors, breaker counters, …)."""
        await self._pool.execute(
            "INSERT INTO state (key, value, reason, changed_by) "
            "VALUES ($1, $2, $3, $4) "
            "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, "
            "reason = EXCLUDED.reason, changed_by = EXCLUDED.changed_by, "
            "changed_at = now()",
            sanitize_for_db(key),
            sanitize_for_db(value),
            sanitize_for_db(reason),
            sanitize_for_db(changed_by),
        )

    async def get_state(self, key: str) -> str | None:
        """Read one machine-state value; None when the key is unset."""
        value: str | None = await self._pool.fetchval(
            "SELECT value FROM state WHERE key = $1", sanitize_for_db(key)
        )
        return value
