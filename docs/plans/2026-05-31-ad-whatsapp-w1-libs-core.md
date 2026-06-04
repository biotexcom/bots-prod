# W1 — Extract intake core to `libs/ad_intake/` + `Channel` + `has_ad` Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move the channel-agnostic ad-intake core out of `ad_telegram/` into a shared `libs/ad_intake/` package, add a `Channel` descriptor and a `has_ad: bool` arg (plus trash-by-phone dedup and optional `name`/`age`) to `IntakeService.submit()`, so a second channel (WhatsApp, W2) can reuse the exact same dedup + round-robin machine — with Telegram behaviour **identical** (it passes `has_ad=True`).

**Architecture:** Variant A (umbrella §3) — one shared core in `libs/`, thin per-channel adapters. `ad_telegram` becomes an adapter that injects the libs `IntakeService` and calls `submit(channel=TELEGRAM_CHANNEL, has_ad=True, …)`. The libs core is channel-agnostic (the `Channel` is a call-site arg, never a DI singleton), so one provider instance serves every channel. Monorepo boundaries hold: `libs/ad_intake` imports nothing from `call_bot`/`potential`/`ad_telegram`/`qa`.

**Tech Stack:** Python 3.13, asyncpg (shared `call_bot` schema), Dishka DI, structlog, pytest-asyncio + hypothesis, fakeredis (e2e).

---

## Read before executing — skill audit trail

Skills READ in main context during planning (subagents forbidden):

- **python-layered-architecture** — READ. W1 is a layer/package extraction; the Protocol-placement rule ("Protocol lives with the consumer") drives keeping `AdIntakeRepo` in `libs/ad_intake/protocols.py` (consumed by the service) rather than folding it into `repo.py` as the design sketched. Import direction stays downward (adapter → libs core → asyncpg).
- **python-design-patterns** — READ. `Channel` is a frozen value object (`@dataclass(frozen=True, slots=True)`); the per-channel pool column is selected via a **whitelist** (not string interpolation); `ad_telegram` is the Adapter wrapping the shared core. No new class hierarchy.
- **postgres-patterns** — READ. Seat query stays `$N`-parameterised; the dynamic pool-flag column is a **whitelist-validated identifier** then interpolated (the one allowed dynamic-SQL path, §1). Trash-by-phone lookup is index-backed by the EXISTING `idx_contact_phones_trash_phone` (migration 011) — no new migration needed. Transactions via `conn.transaction()` unchanged; external calls already outside.
- **python-testing-strategies** — READ. Tests mirror source → unit tests re-home to `tests/libs/ad_intake/`. Mock at the repo boundary (`AsyncMock`). Parametrize the `has_ad` × state branch matrix. Repo tests stay against real Postgres (`xdist_group("call_bot_db")`).
- **test-quality** — READ. The `has_ad=False` no-op paths (obzvon/archived/trash) are the mutation-prone new logic — each gets an explicit unit test. The existing round-robin hypothesis property test is re-homed unchanged.
- **error-handling-patterns** — READ. No new `except` added in the moved core; the adapter's existing broad `except Exception` in `on_submit` (handlers.py) is the documented "no silent failure" surface and is OUT OF W1 SCOPE (the dev-plan backlog tracks the `transfer_flow` narrowing separately — do not touch it here). New branches `log` (INFO) without raising; bugs propagate to middleware.

Skills SKIPPED with proof:

- **telegram-features** — SKIP. W1 changes `handlers.py` only by (a) repointing two imports and (b) adding `channel=`/`has_ad=`/`name=`/`age=` kwargs to one `submit()` call. No new handler, keyboard, FSM state, callback, or Telegram API method.
- **fastapi-patterns** — SKIP. No API routes in W1 (the WhatsApp webhook is W2).
- **docker-patterns** / **docker-networking-images** — SKIP. No Dockerfile/compose/network change.
- **redis-patterns** — SKIP. No Redis code changes; `RedisAdSession` only has its provider relocated, its body untouched.
- **structured-logging** — SKIP (rules already followed via `.claude/rules/logging.md`, in context). New events reuse the existing `structlog.get_logger(__name__)` already in the moved module; all new events are INFO behavioural, untruncated, carry `contact_id`/`channel_source`/`has_ad`. New event names listed in Task 3 + the spec.
- **async-python-patterns** — SKIP. No new task/concurrency/fire-and-forget; the single `submit()` transaction shape is unchanged.
- **python-idioms** — SKIP. Mechanical move preserves modern syntax; no new idiom decisions.
- **python-performance** — SKIP. No loop/N+1 introduced. The one new query (trash-by-phone) runs ONLY on the no-live-match path and is index-backed (migration 011).

---

## File structure

**New package `libs/ad_intake/`** (the shared core):

| File | Responsibility |
|---|---|
| `libs/ad_intake/__init__.py` | Public surface re-exports (`IntakeService`, `AdIntakeRepository`, `AdIntakeRepo`, `Channel`, `ManagerSeat`, `AdDedupMatch`, `IntakeOutcome`, `IntakeKind`, `pick_least_recently_assigned`). |
| `libs/ad_intake/models.py` | Frozen value objects (moved verbatim from `ad_telegram/models/intake.py`; `IntakeKind` gains `"skipped"`). |
| `libs/ad_intake/round_robin.py` | `pick_least_recently_assigned` (moved; import repoint only). |
| `libs/ad_intake/protocols.py` | `AdIntakeRepo` Protocol — the service's consumed boundary (moved from `ad_telegram/services/protocols.py`; gains the trash lookup method). |
| `libs/ad_intake/repo.py` | `AdIntakeRepository` (moved from `ad_telegram/repositories/ad_intake_repo.py`; per-channel seat query + trash lookup + nullable name/age). |
| `libs/ad_intake/channel.py` | **NEW** `Channel` frozen descriptor. |
| `libs/ad_intake/service.py` | `IntakeService.submit()` (moved; generalised with `channel`, `has_ad`, optional `name`/`age`, trash dedup). |

**New libs DI file:**

| File | Responsibility |
|---|---|
| `libs/providers/ad_intake.py` | **NEW** `AdIntakeProvider` — provides `IntakeService` + `AdIntakeRepo` at APP scope (E2: provided ONCE from libs). |

**`ad_telegram/` (thin adapter) — modified:**

| File | Change |
|---|---|
| `ad_telegram/channel.py` | **NEW** `TELEGRAM_CHANNEL = Channel(source=TELEGRAM_AD, pool_flag_column="receives_ad_leads", icon_emoji_id=TELEGRAM_EMOJI_ID)`. |
| `ad_telegram/features/intake/handlers.py` | Import `IntakeService` from `libs.ad_intake`; call `submit(channel=TELEGRAM_CHANNEL, has_ad=True, name=…, age=…, phone_e164=…, telegram_id=…)`. |
| `ad_telegram/providers/ad_intake.py` | Provider now supplies ONLY `RedisAdSession` (rename class → `AdSessionProvider`); stops providing `IntakeService`/`AdIntakeRepo`. |
| `ad_telegram/models/intake.py`, `ad_telegram/services/intake_service.py`, `ad_telegram/services/protocols.py`, `ad_telegram/services/round_robin.py`, `ad_telegram/repositories/ad_intake_repo.py` | **DELETED** (moved to libs). |

**`libs/providers/__init__.py`** — modified: add `AdIntakeProvider()` to `get_libs_providers()`.

**Tests — re-homed to mirror source (`tests/libs/ad_intake/`):**

| New test | From |
|---|---|
| `tests/libs/ad_intake/__init__.py` | new |
| `tests/libs/ad_intake/test_models.py` | new (`IntakeKind` + dataclass smoke) |
| `tests/libs/ad_intake/test_channel.py` | new |
| `tests/libs/ad_intake/test_round_robin.py` | `tests/ad_telegram/services/test_round_robin.py` |
| `tests/libs/ad_intake/test_intake_service.py` | `tests/ad_telegram/services/test_intake_service.py` (+ has_ad matrix) |
| `tests/libs/ad_intake/test_intake_has_uz_phone.py` | `tests/ad_telegram/services/test_intake_has_uz_phone.py` |
| `tests/libs/ad_intake/test_ad_intake_repo.py` | `tests/ad_telegram/repositories/test_ad_intake_repo.py` (+ trash + per-channel seat) |
| `tests/libs/ad_intake/test_provider.py` | split from `tests/ad_telegram/providers/test_ad_intake_provider.py` (libs provider half) |
| `tests/libs/ad_intake/test_no_cross_project_imports.py` | new drift-lock |

**Tests — modified in place:**

| Test | Change |
|---|---|
| `tests/ad_telegram/providers/test_ad_intake_provider.py` → `tests/ad_telegram/providers/test_ad_session_provider.py` | now asserts only `RedisAdSession` resolves from `AdSessionProvider`. |
| `tests/ad_telegram/features/intake/test_flow.py` | imports `IntakeService`/`IntakeOutcome` from `libs.ad_intake`; assert `submit` called with `channel`/`has_ad`. |
| `tests/ad_telegram/scenarios/test_e2e_intake.py` | unchanged behaviourally; verify still green (real libs core via DI). |

---

## Task 1: Move the intake core into `libs/ad_intake/` (behaviour-identical relocation)

This is one atomic move — the 5 modules are tightly coupled, so they relocate together in a single green commit. No signature changes yet (Channel/has_ad/name/age come in Tasks 2–4). `IntakeKind` gains `"skipped"` now so later tasks don't re-touch `models.py`.

**Files:**
- Create: `libs/ad_intake/__init__.py`, `libs/ad_intake/models.py`, `libs/ad_intake/round_robin.py`, `libs/ad_intake/protocols.py`, `libs/ad_intake/repo.py`, `libs/ad_intake/service.py`
- Delete: `ad_telegram/models/intake.py`, `ad_telegram/services/round_robin.py`, `ad_telegram/services/protocols.py`, `ad_telegram/repositories/ad_intake_repo.py`, `ad_telegram/services/intake_service.py`
- Modify: `ad_telegram/features/intake/handlers.py` (import repoint only), `ad_telegram/providers/ad_intake.py` (import repoint only)
- Test (re-home): `tests/libs/ad_intake/__init__.py`, `tests/libs/ad_intake/test_round_robin.py`, `tests/libs/ad_intake/test_intake_service.py`, `tests/libs/ad_intake/test_intake_has_uz_phone.py`, `tests/libs/ad_intake/test_ad_intake_repo.py`, `tests/libs/ad_intake/test_models.py`
- Test (modify): `tests/ad_telegram/features/intake/test_flow.py`, `tests/ad_telegram/providers/test_ad_intake_provider.py`

- [ ] **Step 1: Create the package `__init__` exports**

Create `libs/ad_intake/__init__.py`:

```python
"""Channel-agnostic ad-intake core (dedup + round-robin), shared by ad channels."""

from __future__ import annotations

from libs.ad_intake.channel import Channel
from libs.ad_intake.models import (
    AdDedupMatch,
    IntakeKind,
    IntakeOutcome,
    ManagerSeat,
)
from libs.ad_intake.protocols import AdIntakeRepo
from libs.ad_intake.repo import AdIntakeRepository
from libs.ad_intake.round_robin import pick_least_recently_assigned
from libs.ad_intake.service import IntakeService

__all__ = [
    "AdDedupMatch",
    "AdIntakeRepo",
    "AdIntakeRepository",
    "Channel",
    "IntakeKind",
    "IntakeOutcome",
    "IntakeService",
    "ManagerSeat",
    "pick_least_recently_assigned",
]
```

> Note: `channel.py` does not exist until Task 2. To keep Task 1 importable, temporarily OMIT the `Channel` import + its `__all__` entry in this step, and add them in Task 2. (Listed here in full so the final state is unambiguous.) For Task 1, write the `__init__.py` WITHOUT the `channel` line.

- [ ] **Step 2: Move `models.py` (verbatim) and add `"skipped"` to `IntakeKind`**

Create `libs/ad_intake/models.py`:

```python
"""Frozen value objects crossing the repo↔service↔adapter boundary."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal


@dataclass(frozen=True, slots=True)
class ManagerSeat:
    """A round-robin candidate: who, what name, last ad-lead assignment."""

    telegram_id: int
    pseudonym: str
    last_assigned_at: datetime | None


@dataclass(frozen=True, slots=True)
class AdDedupMatch:
    """An existing live contact found by phone at submit time."""

    contact_id: int
    status: str
    assigned_pseudonym: str | None


type IntakeKind = Literal["created", "refreshed", "already_assigned", "skipped"]


@dataclass(frozen=True, slots=True)
class IntakeOutcome:
    """Result of a submit: what happened + which manager to name (if any).

    ``skipped`` = a deliberate no-op (existing/archived/trashed contact with
    ``has_ad=False``); ``contact_id`` then points at the matched row.
    """

    kind: IntakeKind
    contact_id: int
    manager_pseudonym: str | None
```

- [ ] **Step 3: Move `round_robin.py` (repoint import)**

Create `libs/ad_intake/round_robin.py` — identical to the original except line 7:

```python
"""Round-robin pick — pure strategy (least-recently-assigned, NULLS first)."""

from __future__ import annotations

from datetime import UTC, datetime

from libs.ad_intake.models import ManagerSeat

_NEVER = datetime.min.replace(tzinfo=UTC)


def pick_least_recently_assigned(seats: list[ManagerSeat]) -> ManagerSeat | None:
    """Pick the seat assigned an ad lead least recently.

    Never-assigned seats (``last_assigned_at is None``) sort first (NULLS
    FIRST), then oldest assignment, then lowest ``telegram_id`` for a
    deterministic tie-break. ``None`` is substituted with a tz-aware minimum so
    every key element is comparable.
    """
    if not seats:
        return None
    return min(
        seats,
        key=lambda s: (s.last_assigned_at or _NEVER, s.telegram_id),
    )
```

- [ ] **Step 4: Move `protocols.py` (repoint import)**

Create `libs/ad_intake/protocols.py` — identical to the original except the import line (the trash method is added in Task 3; do NOT add it yet):

```python
"""Repository Protocol — defined where it is consumed (the service layer)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import asyncpg

from libs.ad_intake.models import AdDedupMatch, ManagerSeat


@runtime_checkable
class AdIntakeRepo(Protocol):
    async def find_live_contact_by_phone_on_conn(
        self, conn: asyncpg.Connection, phone: str
    ) -> AdDedupMatch | None: ...

    async def get_ad_receiver_seats_on_conn(
        self, conn: asyncpg.Connection
    ) -> list[ManagerSeat]: ...

    async def get_active_seats_on_conn(
        self, conn: asyncpg.Connection
    ) -> list[ManagerSeat]: ...

    async def create_ad_contact_on_conn(
        self,
        conn: asyncpg.Connection,
        *,
        name: str,
        age: int,
        source: str,
        assigned_to: int | None,
        has_uz_phone: bool,
    ) -> int: ...

    async def replace_primary_phone_on_conn(
        self, conn: asyncpg.Connection, contact_id: int, *, phone: str
    ) -> None: ...

    async def refresh_ad_contact_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        *,
        source: str,
        assigned_to: int | None,
    ) -> None: ...

    async def set_source_on_conn(
        self, conn: asyncpg.Connection, contact_id: int, *, source: str
    ) -> None: ...

    def acquire(self) -> asyncpg.pool.PoolAcquireContext: ...
```

- [ ] **Step 5: Move `repo.py` (repoint import only — seat-query + trash changes come later)**

Create `libs/ad_intake/repo.py` — copy `ad_telegram/repositories/ad_intake_repo.py` verbatim, changing ONLY the model import line to `from libs.ad_intake.models import AdDedupMatch, ManagerSeat`. Keep `from libs.common.ad_sources import AD_SOURCES` and the `_AD_SOURCE_LIST`/`_seats` body unchanged in this task (Task 2 reshapes the seat query). Keep the module docstring noting the cross-project-free `call_bot.*` access pattern.

- [ ] **Step 6: Move `service.py` (repoint imports only)**

Create `libs/ad_intake/service.py` — copy `ad_telegram/services/intake_service.py` verbatim, changing ONLY the three import lines:

```python
from libs.ad_intake.models import IntakeOutcome, ManagerSeat
from libs.ad_intake.protocols import AdIntakeRepo
from libs.ad_intake.round_robin import pick_least_recently_assigned
```

Leave `from libs.common.ad_sources import TELEGRAM_AD` and `from libs.common.phone import has_uz_number, normalize_phone` and the `submit()` body unchanged in this task (Tasks 2–4 generalise it).

- [ ] **Step 7: Delete the five originals**

```bash
git rm ad_telegram/models/intake.py ad_telegram/services/round_robin.py \
       ad_telegram/services/protocols.py ad_telegram/repositories/ad_intake_repo.py \
       ad_telegram/services/intake_service.py
```

- [ ] **Step 8: Repoint the two remaining ad_telegram importers**

In `ad_telegram/features/intake/handlers.py` line 27, replace:

```python
from ad_telegram.services.intake_service import IntakeService
```
with:
```python
from libs.ad_intake import IntakeService
```

In `ad_telegram/providers/ad_intake.py`, replace the three moved imports:

```python
from ad_telegram.repositories.ad_intake_repo import AdIntakeRepository
from ad_telegram.services.intake_service import IntakeService
from ad_telegram.services.protocols import AdIntakeRepo
```
with:
```python
from libs.ad_intake import AdIntakeRepo, AdIntakeRepository, IntakeService
```
(Provider body unchanged in this task — it still provides all three; the split is Task 5.)

- [ ] **Step 9: Re-home the unit tests (update imports only)**

Create `tests/libs/ad_intake/__init__.py` (empty). Move the four unit-test files, changing every `from ad_telegram.models.intake import …` → `from libs.ad_intake import …`, `from ad_telegram.services.round_robin import …` → `from libs.ad_intake import …`, `from ad_telegram.services.intake_service import …` → `from libs.ad_intake import …`, `from ad_telegram.repositories.ad_intake_repo import …` → `from libs.ad_intake import …`:

```bash
git mv tests/ad_telegram/services/test_round_robin.py tests/libs/ad_intake/test_round_robin.py
git mv tests/ad_telegram/services/test_intake_service.py tests/libs/ad_intake/test_intake_service.py
git mv tests/ad_telegram/services/test_intake_has_uz_phone.py tests/libs/ad_intake/test_intake_has_uz_phone.py
git mv tests/ad_telegram/repositories/test_ad_intake_repo.py tests/libs/ad_intake/test_ad_intake_repo.py
```

Then edit each moved file's imports to `from libs.ad_intake import …`. The `test_ad_intake_repo.py` `pytestmark` block (`xdist_group("call_bot_db")`) and the `# noqa: E402` imports stay; only the `AdIntakeRepository` import line changes.

- [ ] **Step 10: Add a tiny models smoke test**

Create `tests/libs/ad_intake/test_models.py`:

```python
"""IntakeKind + value-object smoke (frozen, slots)."""

from __future__ import annotations

import pytest

from libs.ad_intake import AdDedupMatch, IntakeOutcome, ManagerSeat


def test_intake_outcome_supports_skipped() -> None:
    out = IntakeOutcome(kind="skipped", contact_id=7, manager_pseudonym=None)
    assert out.kind == "skipped"


def test_value_objects_are_frozen() -> None:
    seat = ManagerSeat(telegram_id=1, pseudonym="P", last_assigned_at=None)
    with pytest.raises(AttributeError):
        seat.telegram_id = 2  # type: ignore[misc]
    match = AdDedupMatch(contact_id=1, status="new", assigned_pseudonym=None)
    with pytest.raises(AttributeError):
        match.status = "x"  # type: ignore[misc]
```

- [ ] **Step 11: Repoint the two in-place ad_telegram tests' imports**

In `tests/ad_telegram/features/intake/test_flow.py` lines 20 + 22, replace:
```python
from ad_telegram.models.intake import IntakeOutcome
...
from ad_telegram.services.intake_service import IntakeService
```
with:
```python
from libs.ad_intake import IntakeOutcome, IntakeService
```

In `tests/ad_telegram/providers/test_ad_intake_provider.py` line 14, replace:
```python
from ad_telegram.services.intake_service import IntakeService
```
with:
```python
from libs.ad_intake import IntakeService
```
(This test is split/renamed in Task 5; for now just keep it green.)

- [ ] **Step 12: Run the full default suite**

Run: `pytest tests/ad_telegram/ tests/libs/ad_intake/ -q`
Expected: PASS (all re-homed + in-place tests green; behaviour unchanged).

- [ ] **Step 13: Commit**

```bash
git add libs/ad_intake tests/libs/ad_intake ad_telegram tests/ad_telegram
git commit -m "refactor(ad_intake): move intake core ad_telegram -> libs/ad_intake (behaviour-identical)"
```

---

## Task 2: Add `Channel` descriptor + per-channel seat query (whitelist column + per-source recency)

`Channel` is threaded into `submit()` and the seat query. Telegram's channel uses the column that exists today (`receives_ad_leads`, E1) and source `telegram_ad`, so behaviour is preserved.

**Files:**
- Create: `libs/ad_intake/channel.py`, `ad_telegram/channel.py`
- Modify: `libs/ad_intake/__init__.py` (add `Channel`), `libs/ad_intake/repo.py` (whitelist + per-source recency), `libs/ad_intake/protocols.py` (seat method signatures), `libs/ad_intake/service.py` (`submit(channel=…)`, `_pick_seat(channel)`), `ad_telegram/features/intake/handlers.py` (pass `channel=TELEGRAM_CHANNEL`)
- Test: `tests/libs/ad_intake/test_channel.py` (new), `tests/libs/ad_intake/test_ad_intake_repo.py` (per-channel seat), `tests/libs/ad_intake/test_intake_service.py` (channel threading)

- [ ] **Step 1: Write the failing `Channel` test**

Create `tests/libs/ad_intake/test_channel.py`:

```python
"""Channel descriptor — frozen, carries source/pool-column/icon."""

from __future__ import annotations

import pytest

from libs.ad_intake import Channel


def test_channel_fields() -> None:
    ch = Channel(source="telegram_ad", pool_flag_column="receives_ad_leads", icon_emoji_id="123")
    assert ch.source == "telegram_ad"
    assert ch.pool_flag_column == "receives_ad_leads"
    assert ch.icon_emoji_id == "123"


def test_channel_is_frozen() -> None:
    ch = Channel(source="telegram_ad", pool_flag_column="receives_ad_leads", icon_emoji_id="123")
    with pytest.raises(AttributeError):
        ch.source = "x"  # type: ignore[misc]
```

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/libs/ad_intake/test_channel.py -q`
Expected: FAIL with `ImportError: cannot import name 'Channel'`.

- [ ] **Step 3: Create `Channel`**

Create `libs/ad_intake/channel.py`:

```python
"""Channel descriptor — the per-source knobs the shared intake core needs.

A ``Channel`` is a CALL-SITE argument to ``IntakeService.submit`` (never a DI
singleton), so one shared service instance serves every channel. ``has_ad`` is
NOT a channel field — it is a per-submit signal (umbrella §5).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Channel:
    source: str  # "telegram_ad" | "whatsapp" — written to contacts.source
    pool_flag_column: str  # managers boolean column gating the round-robin pool
    icon_emoji_id: str  # custom-emoji id for the fresh-lead badge (used in W2)
```

Then add `Channel` to `libs/ad_intake/__init__.py` (the import line + `__all__` entry deferred in Task 1).

- [ ] **Step 4: Run the Channel test — PASS**

Run: `pytest tests/libs/ad_intake/test_channel.py -q`
Expected: PASS.

- [ ] **Step 5: Write the failing per-channel seat-query repo test**

Add to `tests/libs/ad_intake/test_ad_intake_repo.py` (keep the existing `_mk_manager`/`test_pools_and_last_assigned`; this adds per-source isolation + whitelist guard):

```python
import pytest  # ensure imported


async def test_seats_recency_is_per_source(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    await _mk_manager(test_pool, 8401, receives=True)
    # 8401's only assignment is a WHATSAPP-source contact → must NOT count when
    # measuring recency over the telegram_ad source.
    await test_pool.execute(
        "INSERT INTO call_bot.contacts (name, status, source, assigned_to, assigned_at)"
        " VALUES ('w', 'called', 'whatsapp', 8401, now())"
    )
    async with test_pool.acquire() as conn:
        seats = await repo.get_ad_receiver_seats_on_conn(
            conn, pool_flag_column="receives_ad_leads", recency_source="telegram_ad"
        )
    seat = next(s for s in seats if s.telegram_id == 8401)
    assert seat.last_assigned_at is None  # whatsapp assignment ignored for telegram_ad


async def test_seats_rejects_unknown_pool_column(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    async with test_pool.acquire() as conn:
        with pytest.raises(ValueError, match="pool_flag_column"):
            await repo.get_ad_receiver_seats_on_conn(
                conn, pool_flag_column="is_active; DROP TABLE", recency_source="telegram_ad"
            )
```

Also update the EXISTING `test_pools_and_last_assigned` calls to the new signatures:
```python
        pool_a = await repo.get_ad_receiver_seats_on_conn(
            conn, pool_flag_column="receives_ad_leads", recency_source="telegram_ad"
        )
        pool_b = await repo.get_active_seats_on_conn(conn, recency_source="telegram_ad")
```

- [ ] **Step 6: Run to verify failure**

Run: `pytest tests/libs/ad_intake/test_ad_intake_repo.py -q`
Expected: FAIL (`TypeError: get_ad_receiver_seats_on_conn() got an unexpected keyword argument 'pool_flag_column'`).

- [ ] **Step 7: Reshape the repo seat query (whitelist column + per-source recency)**

In `libs/ad_intake/repo.py`: remove `from libs.common.ad_sources import AD_SOURCES` and `_AD_SOURCE_LIST`. Add the whitelist and rewrite the seat methods:

```python
# Allowed round-robin pool-flag columns. Whitelist (not interpolation of raw
# input) — security.md §5 / postgres-patterns §1. W2 adds
# "receives_whatsapp_ad_leads" + "receives_telegram_ad_leads" once migration
# 014 creates them; W1 ships no migration so only the existing column is listed.
_POOL_FLAG_COLUMNS: frozenset[str] = frozenset({"receives_ad_leads"})


async def get_ad_receiver_seats_on_conn(
    self, conn: asyncpg.Connection, *, pool_flag_column: str, recency_source: str
) -> list[ManagerSeat]:
    if pool_flag_column not in _POOL_FLAG_COLUMNS:
        raise ValueError(f"pool_flag_column not whitelisted: {pool_flag_column!r}")
    return await self._seats(
        conn, pool_flag_column=pool_flag_column, recency_source=recency_source
    )


async def get_active_seats_on_conn(
    self, conn: asyncpg.Connection, *, recency_source: str
) -> list[ManagerSeat]:
    return await self._seats(
        conn, pool_flag_column=None, recency_source=recency_source
    )


async def _seats(
    self,
    conn: asyncpg.Connection,
    *,
    pool_flag_column: str | None,
    recency_source: str,
) -> list[ManagerSeat]:
    # pool_flag_column is whitelist-validated by the caller before reaching the
    # f-string; recency_source is a bound $1 parameter. No raw interpolation.
    pool_filter = f"AND m.{pool_flag_column}" if pool_flag_column else ""
    rows = await conn.fetch(
        f"""SELECT m.telegram_id, m.pseudonym, last.last_at AS last_assigned_at
            FROM call_bot.managers m
            LEFT JOIN (
                SELECT assigned_to, max(assigned_at) AS last_at
                FROM call_bot.contacts
                WHERE source = $1 AND assigned_to IS NOT NULL
                GROUP BY assigned_to
            ) last ON last.assigned_to = m.telegram_id
            WHERE m.is_active {pool_filter}""",
        recency_source,
    )
    return [
        ManagerSeat(
            telegram_id=r["telegram_id"],
            pseudonym=r["pseudonym"],
            last_assigned_at=r["last_assigned_at"],
        )
        for r in rows
    ]
```

Update `libs/ad_intake/protocols.py` seat-method signatures to match:

```python
    async def get_ad_receiver_seats_on_conn(
        self, conn: asyncpg.Connection, *, pool_flag_column: str, recency_source: str
    ) -> list[ManagerSeat]: ...

    async def get_active_seats_on_conn(
        self, conn: asyncpg.Connection, *, recency_source: str
    ) -> list[ManagerSeat]: ...
```

- [ ] **Step 8: Thread `Channel` through the service**

In `libs/ad_intake/service.py`: add `channel: Channel` as the first keyword arg of `submit()` and use `channel.source` everywhere `TELEGRAM_AD` was used; pass `channel` to `_pick_seat`. Remove `from libs.common.ad_sources import TELEGRAM_AD`. Add `from libs.ad_intake.channel import Channel`. (Full body lands in Task 3; for this task make the minimal edits: signature `async def submit(self, *, channel: Channel, telegram_id: int, name: str, age: int, phone_e164: str)`, replace `source=TELEGRAM_AD` → `source=channel.source`, and:)

```python
async def _pick_seat(self, conn: object, channel: Channel) -> ManagerSeat | None:
    pool_a = await self._repo.get_ad_receiver_seats_on_conn(
        conn, pool_flag_column=channel.pool_flag_column, recency_source=channel.source
    )
    seat = pick_least_recently_assigned(pool_a)
    if seat is not None:
        return seat
    pool_b = await self._repo.get_active_seats_on_conn(
        conn, recency_source=channel.source
    )
    return pick_least_recently_assigned(pool_b)
```
And the `submit()` call to `_pick_seat(conn)` becomes `_pick_seat(conn, channel)`.

- [ ] **Step 9: Update service unit tests + has_uz_phone tests to pass `channel`**

In `tests/libs/ad_intake/test_intake_service.py` and `test_intake_has_uz_phone.py`, add at top:
```python
from libs.ad_intake import Channel

_TG = Channel(source="telegram_ad", pool_flag_column="receives_ad_leads", icon_emoji_id="i")
```
and change every `svc.submit(telegram_id=…, name=…, age=…, phone_e164=…)` to include `channel=_TG`. Update the mock-repo helpers so `get_ad_receiver_seats_on_conn` / `get_active_seats_on_conn` accept the new kwargs (AsyncMock already tolerates kwargs; no change needed unless an `assert_called_with` pins args — none do).

- [ ] **Step 10: Define + wire the Telegram channel**

Create `ad_telegram/channel.py`:

```python
"""The Telegram ad channel — pool column that exists today (W1 ships no migration)."""

from __future__ import annotations

from libs.ad_intake import Channel
from libs.common.ad_sources import TELEGRAM_AD
from libs.telegram.custom_emoji import TELEGRAM_EMOJI_ID

TELEGRAM_CHANNEL = Channel(
    source=TELEGRAM_AD,
    pool_flag_column="receives_ad_leads",
    icon_emoji_id=TELEGRAM_EMOJI_ID,
)
```

In `ad_telegram/features/intake/handlers.py` `on_submit`, change the call to pass `channel=TELEGRAM_CHANNEL` (add `from ad_telegram.channel import TELEGRAM_CHANNEL` at top):

```python
            outcome = await intake.submit(
                channel=TELEGRAM_CHANNEL,
                telegram_id=tid,
                name=name,
                age=int(data["age"]),
                phone_e164=str(data["phone"]),
            )
```

- [ ] **Step 11: Run the affected tests**

Run: `pytest tests/libs/ad_intake/ tests/ad_telegram/ -q`
Expected: PASS.

- [ ] **Step 12: Commit**

```bash
git add libs/ad_intake ad_telegram tests/libs/ad_intake tests/ad_telegram
git commit -m "feat(ad_intake): add Channel + per-channel seat query (whitelist column, per-source recency)"
```

---

## Task 3: Add `has_ad` branch matrix + trash-by-phone dedup

`submit()` gains `has_ad: bool`. The dedup table (umbrella §2.6 / §15 E4) becomes: new phone → create always; obzvon-stage → refresh iff `has_ad` else skip; archived (live) → new заявка iff `has_ad` else skip; in-work → source only; trash-by-phone → new заявка iff `has_ad` else skip. Telegram passes `has_ad=True` → identical to today.

**Files:**
- Modify: `libs/ad_intake/protocols.py` (add `find_trashed_contact_by_phone_on_conn`), `libs/ad_intake/repo.py` (implement it), `libs/ad_intake/service.py` (restructure `submit`), `ad_telegram/features/intake/handlers.py` (pass `has_ad=True`)
- Test: `tests/libs/ad_intake/test_intake_service.py` (branch matrix), `tests/libs/ad_intake/test_ad_intake_repo.py` (trash lookup)

- [ ] **Step 1: Write the failing `has_ad` branch-matrix tests (service)**

Add to `tests/libs/ad_intake/test_intake_service.py` (the existing `_make_repo` returns an `AsyncMock`; extend it so `find_trashed_contact_by_phone_on_conn` is configurable — default `None`):

```python
# In _make_repo(...), add a `trashed_id: int | None = None` parameter and:
#     repo.find_trashed_contact_by_phone_on_conn.return_value = trashed_id


async def test_obzvon_match_no_ad_is_skipped() -> None:
    repo = _make_repo(
        dedup=AdDedupMatch(contact_id=42, status="called", assigned_pseudonym=None),
        pool_a=[_seat(8001)],
    )
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG, telegram_id=1, name="A", age=20, phone_e164="+998901112233",
        has_ad=False,
    )
    assert out.kind == "skipped"
    assert out.contact_id == 42
    repo.refresh_ad_contact_on_conn.assert_not_awaited()
    repo.create_ad_contact_on_conn.assert_not_awaited()


async def test_archived_match_no_ad_is_skipped() -> None:
    repo = _make_repo(
        dedup=AdDedupMatch(contact_id=42, status="archived", assigned_pseudonym=None),
        pool_a=[_seat(8001)],
    )
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG, telegram_id=1, name="A", age=20, phone_e164="+998901112233",
        has_ad=False,
    )
    assert out.kind == "skipped"
    repo.create_ad_contact_on_conn.assert_not_awaited()


async def test_archived_match_with_ad_creates_new() -> None:
    repo = _make_repo(
        dedup=AdDedupMatch(contact_id=42, status="archived", assigned_pseudonym=None),
        pool_a=[_seat(8001)],
    )
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG, telegram_id=1, name="A", age=20, phone_e164="+998901112233",
        has_ad=True,
    )
    assert out.kind == "created"
    repo.create_ad_contact_on_conn.assert_awaited_once()


async def test_trash_match_with_ad_creates_new() -> None:
    repo = _make_repo(dedup=None, pool_a=[_seat(8001)], trashed_id=99)
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG, telegram_id=1, name="A", age=20, phone_e164="+998901112233",
        has_ad=True,
    )
    assert out.kind == "created"
    repo.create_ad_contact_on_conn.assert_awaited_once()


async def test_trash_match_no_ad_is_skipped() -> None:
    repo = _make_repo(dedup=None, pool_a=[_seat(8001)], trashed_id=99)
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG, telegram_id=1, name="A", age=20, phone_e164="+998901112233",
        has_ad=False,
    )
    assert out.kind == "skipped"
    assert out.contact_id == 99
    repo.create_ad_contact_on_conn.assert_not_awaited()


async def test_no_match_creates_regardless_of_has_ad() -> None:
    repo = _make_repo(dedup=None, pool_a=[_seat(8001)], trashed_id=None)
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG, telegram_id=1, name="A", age=20, phone_e164="+998901112233",
        has_ad=False,
    )
    assert out.kind == "created"  # brand-new phone always enters
```

Also update the EXISTING matrix tests (`test_obzvon_stage_match_refreshes_same_row`, `test_archived_match_creates_new_per_spec`, `test_in_work_sets_source_only`, `test_new_contact_*`, `test_empty_pool_*`, `test_zero_managers_*`) to pass `has_ad=True` so they keep asserting today's behaviour.

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/libs/ad_intake/test_intake_service.py -q`
Expected: FAIL (`submit()` has no `has_ad`; `skipped` paths missing).

- [ ] **Step 3: Add the trash-lookup Protocol method**

In `libs/ad_intake/protocols.py`, add to `AdIntakeRepo`:

```python
    async def find_trashed_contact_by_phone_on_conn(
        self, conn: asyncpg.Connection, phone: str
    ) -> int | None: ...
```

- [ ] **Step 4: Implement the trash lookup (index-backed by migration 011)**

In `libs/ad_intake/repo.py`, add the method (returns the original contact id of the newest trash row for this phone, or `None`):

```python
async def find_trashed_contact_by_phone_on_conn(
    self, conn: asyncpg.Connection, phone: str
) -> int | None:
    # contact_phones_trash.phone is indexed (migration 011). After migration
    # 012 the trash PK is trash_id; the `id` column preserves the original
    # contact id. Newest trashing wins (E7 parity with the live lookup).
    return await conn.fetchval(
        """SELECT ct.id
           FROM call_bot.contact_phones_trash cpt
           JOIN call_bot.contacts_trash ct ON ct.trash_id = cpt.contact_trash_id
           WHERE cpt.phone = $1
           ORDER BY ct.trashed_at DESC NULLS LAST, ct.trash_id DESC
           LIMIT 1""",
        phone,
    )
```

- [ ] **Step 5: Restructure `submit()` with the `has_ad` matrix + full logging**

Replace `libs/ad_intake/service.py` `submit()` with (note the new INFO events `intake_submit_started`/`intake_submit_completed`, `ad_lead_archived_resurfaced`, `ad_lead_trash_resurfaced`, `ad_lead_skipped_no_signal`):

```python
async def submit(
    self,
    *,
    channel: Channel,
    telegram_id: int | None = None,
    name: str | None,
    age: int | None,
    phone_e164: str,
    has_ad: bool,
) -> IntakeOutcome:
    """Create/refresh/keep/skip a contact for this phone in ONE transaction.

    ``has_ad`` is the raise signal: an EXISTING obzvon-stage / archived /
    trashed contact only moves up when ``has_ad`` is True; otherwise it is a
    deliberate no-op (``skipped``). A brand-new phone always enters regardless.
    Telegram always passes ``has_ad=True`` (a form submit is a deliberate
    signal) so its behaviour is unchanged.
    """
    phone = normalize_phone(phone_e164)  # digits, no '+'
    dialable = has_uz_number([phone])  # Phase B: only UZ numbers are dialable
    logger.info(
        "intake_submit_started",
        channel_source=channel.source,
        has_ad=has_ad,
        dialable=dialable,
        telegram_id=telegram_id,
    )
    async with self._repo.acquire() as conn, conn.transaction():
        match = await self._repo.find_live_contact_by_phone_on_conn(conn, phone)

        if match is not None and match.status in _IN_WORK:
            await self._repo.set_source_on_conn(
                conn, match.contact_id, source=channel.source
            )
            logger.info(
                "ad_lead_reapplied_assigned",
                contact_id=match.contact_id,
                telegram_id=telegram_id,
            )
            return self._completed(
                IntakeOutcome(
                    kind="already_assigned",
                    contact_id=match.contact_id,
                    manager_pseudonym=match.assigned_pseudonym,
                ),
                channel=channel,
            )

        if match is not None and match.status in _OBZVON_STAGE:
            if not has_ad:
                return self._skip(match.contact_id, channel, telegram_id, from_trash=False)
            seat = await self._pick_seat(conn, channel)
            assigned_to = seat.telegram_id if seat else None
            await self._repo.refresh_ad_contact_on_conn(
                conn, match.contact_id, source=channel.source, assigned_to=assigned_to
            )
            logger.info(
                "ad_lead_duplicate_resurfaced",
                contact_id=match.contact_id,
                assigned_to=assigned_to,
                telegram_id=telegram_id,
            )
            return self._completed(
                IntakeOutcome(
                    kind="refreshed",
                    contact_id=match.contact_id,
                    manager_pseudonym=seat.pseudonym if seat else None,
                ),
                channel=channel,
            )

        if match is not None:  # archived (or any other live status)
            if not has_ad:
                return self._skip(match.contact_id, channel, telegram_id, from_trash=False)
            logger.info(
                "ad_lead_archived_resurfaced",
                contact_id=match.contact_id,
                telegram_id=telegram_id,
            )
            return self._completed(
                await self._create(conn, channel, name, age, dialable, phone),
                channel=channel,
            )

        # No live match — check trash by phone (E4).
        trashed_id = await self._repo.find_trashed_contact_by_phone_on_conn(conn, phone)
        if trashed_id is not None and not has_ad:
            return self._skip(trashed_id, channel, telegram_id, from_trash=True)
        if trashed_id is not None:
            logger.info(
                "ad_lead_trash_resurfaced",
                trashed_contact_id=trashed_id,
                telegram_id=telegram_id,
            )

        return self._completed(
            await self._create(conn, channel, name, age, dialable, phone),
            channel=channel,
        )

def _skip(
    self, contact_id: int, channel: Channel, telegram_id: int | None, *, from_trash: bool
) -> IntakeOutcome:
    logger.info(
        "ad_lead_skipped_no_signal",
        contact_id=contact_id,
        channel_source=channel.source,
        from_trash=from_trash,
        telegram_id=telegram_id,
    )
    outcome = IntakeOutcome(kind="skipped", contact_id=contact_id, manager_pseudonym=None)
    return self._completed(outcome, channel=channel)

def _completed(self, outcome: IntakeOutcome, *, channel: Channel) -> IntakeOutcome:
    logger.info(
        "intake_submit_completed",
        kind=outcome.kind,
        contact_id=outcome.contact_id,
        channel_source=channel.source,
    )
    return outcome

async def _create(
    self,
    conn: object,
    channel: Channel,
    name: str | None,
    age: int | None,
    dialable: bool,
    phone: str,
) -> IntakeOutcome:
    seat = await self._pick_seat(conn, channel)
    assigned_to = seat.telegram_id if seat else None
    contact_id = await self._repo.create_ad_contact_on_conn(
        conn,
        name=name,
        age=age,
        source=channel.source,
        assigned_to=assigned_to,
        has_uz_phone=dialable,
    )
    await self._repo.replace_primary_phone_on_conn(conn, contact_id, phone=phone)
    if assigned_to is not None:
        logger.info("round_robin_assigned", contact_id=contact_id, manager_id=assigned_to)
    return IntakeOutcome(
        kind="created",
        contact_id=contact_id,
        manager_pseudonym=seat.pseudonym if seat else None,
    )
```

(Keep `_IN_WORK`, `_OBZVON_STAGE`, `_pick_seat` from Task 2. Note `name`/`age` are typed `str | None`/`int | None` here to land Task 4's signature; the repo still types them non-null until Task 4 Step 3 — mypy will flag this, so do Task 4 in the SAME session before running mypy, or temporarily keep `name: str, age: int` here and widen in Task 4. Recommended: keep `str`/`int` in this task, widen to `| None` in Task 4.)

> Decision: to keep each task independently green, in THIS task type `submit`'s `name: str, age: int` (non-null) and the `_create` helper likewise; Task 4 widens both to `| None`. The branch logic above is unaffected.

- [ ] **Step 6: Add the repo trash-lookup integration test**

Add to `tests/libs/ad_intake/test_ad_intake_repo.py`:

```python
async def test_find_trashed_contact_by_phone(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    raw = parse_uz_phone("998907778899")
    assert raw is not None
    phone = normalize_phone(raw)
    # Create then trash a contact so contacts_trash + contact_phones_trash hold it.
    cid = await test_pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status) VALUES ('T','new') RETURNING id"
    )
    await test_pool.execute(
        "INSERT INTO call_bot.contact_phones (contact_id, phone, is_primary)"
        " VALUES ($1, $2, true)",
        cid,
        phone,
    )
    await test_pool.execute("SELECT call_bot.move_to_trash($1, 'manual', NULL)", cid)
    async with test_pool.acquire() as conn:
        found = await repo.find_trashed_contact_by_phone_on_conn(conn, phone)
        missing = await repo.find_trashed_contact_by_phone_on_conn(conn, "998900000000")
    assert found == cid  # original contact id preserved
    assert missing is None
```

> Verify the `move_to_trash` RPC signature in `db/migrations/call_bot/012_*.sql` before running (args: `p_contact_id`, `p_reason`, `p_by`). Adjust the call if the signature differs.

- [ ] **Step 7: Pass `has_ad=True` from the Telegram adapter**

In `ad_telegram/features/intake/handlers.py` `on_submit`, add `has_ad=True` to the `submit()` call.

- [ ] **Step 8: Run the affected tests**

Run: `pytest tests/libs/ad_intake/ tests/ad_telegram/ -q`
Expected: PASS.

- [ ] **Step 9: Commit**

```bash
git add libs/ad_intake ad_telegram tests/libs/ad_intake
git commit -m "feat(ad_intake): has_ad raise-signal + trash-by-phone dedup (skipped no-op branch)"
```

---

## Task 4: Optional `name` / `age` (nullable for non-form channels)

Telegram always supplies both; WhatsApp (W2) may have only `name` (age NULL). Columns are already nullable, so the INSERT tolerates NULL.

**Files:**
- Modify: `libs/ad_intake/service.py` (widen `submit`/`_create` to `name: str | None`, `age: int | None`), `libs/ad_intake/protocols.py` + `libs/ad_intake/repo.py` (`create_ad_contact_on_conn` accepts nullable)
- Test: `tests/libs/ad_intake/test_intake_service.py` (None name/age), `tests/libs/ad_intake/test_ad_intake_repo.py` (NULL persists)

- [ ] **Step 1: Write the failing nullable tests**

Add to `tests/libs/ad_intake/test_intake_service.py`:

```python
async def test_create_accepts_null_name_and_age() -> None:
    repo = _make_repo(dedup=None, pool_a=[_seat(8001)])
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_TG, telegram_id=None, name=None, age=None,
        phone_e164="+998901112233", has_ad=True,
    )
    assert out.kind == "created"
    _, kwargs = repo.create_ad_contact_on_conn.await_args
    assert kwargs["name"] is None
    assert kwargs["age"] is None
```

Add to `tests/libs/ad_intake/test_ad_intake_repo.py`:

```python
async def test_create_persists_null_name_and_age(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    async with test_pool.acquire() as conn, conn.transaction():
        cid = await repo.create_ad_contact_on_conn(
            conn, name=None, age=None, source="whatsapp",
            assigned_to=None, has_uz_phone=True,
        )
    row = await test_pool.fetchrow(
        "SELECT name, age, source FROM call_bot.contacts WHERE id=$1", cid
    )
    assert row is not None
    assert row["name"] is None
    assert row["age"] is None
    assert row["source"] == "whatsapp"
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/libs/ad_intake/ -q -k "null"`
Expected: FAIL (mypy/type or `None` rejected) — or PASS at runtime but mypy flags; run `mypy` to confirm the contract.

- [ ] **Step 3: Widen the signatures**

In `libs/ad_intake/service.py`: `submit(..., name: str | None, age: int | None, ...)` and `_create(..., name: str | None, age: int | None, ...)`.

In `libs/ad_intake/protocols.py` + `libs/ad_intake/repo.py`, change `create_ad_contact_on_conn` params to `name: str | None`, `age: int | None`. The SQL is unchanged (asyncpg binds `None` → SQL NULL).

- [ ] **Step 4: Run tests + mypy**

Run: `pytest tests/libs/ad_intake/ -q && mypy libs/ad_intake`
Expected: PASS, no type errors.

- [ ] **Step 5: Commit**

```bash
git add libs/ad_intake tests/libs/ad_intake
git commit -m "feat(ad_intake): accept optional name/age (nullable for non-form channels)"
```

---

## Task 5: DI move — provide the libs core ONCE (E2)

`IntakeService` + `AdIntakeRepo` move to a libs provider registered via `get_libs_providers()`. `ad_telegram`'s provider keeps ONLY `RedisAdSession`. This prevents a Dishka duplicate-provider error once W2 also injects `IntakeService`.

**Files:**
- Create: `libs/providers/ad_intake.py`
- Modify: `libs/providers/__init__.py` (register `AdIntakeProvider`), `ad_telegram/providers/ad_intake.py` (keep only session, rename class → `AdSessionProvider`)
- Test: `tests/libs/ad_intake/test_provider.py` (new), rename `tests/ad_telegram/providers/test_ad_intake_provider.py` → `test_ad_session_provider.py`

- [ ] **Step 1: Write the failing libs-provider test**

Create `tests/libs/ad_intake/test_provider.py`:

```python
"""The libs AdIntakeProvider resolves IntakeService + AdIntakeRepo (APP scope)."""

from __future__ import annotations

from unittest.mock import MagicMock

import asyncpg
import pytest
from dishka import Provider, Scope, make_async_container, provide

from libs.ad_intake import AdIntakeRepo, IntakeService
from libs.providers.ad_intake import AdIntakeProvider


class _PoolStub(Provider):
    scope = Scope.APP

    @provide
    def pool(self) -> asyncpg.Pool:
        return MagicMock(spec=asyncpg.Pool)


@pytest.mark.asyncio
async def test_resolves_service_and_repo() -> None:
    container = make_async_container(_PoolStub(), AdIntakeProvider())
    try:
        assert isinstance(await container.get(IntakeService), IntakeService)
        assert isinstance(await container.get(AdIntakeRepo), AdIntakeRepo)
    finally:
        await container.close()
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/libs/ad_intake/test_provider.py -q`
Expected: FAIL (`ModuleNotFoundError: libs.providers.ad_intake`).

- [ ] **Step 3: Create the libs provider**

Create `libs/providers/ad_intake.py`:

```python
"""Dishka wiring for the shared ad-intake core (APP scope, stateless).

Provided ONCE from libs (E2 / umbrella §3) so multiple channel adapters
(ad_telegram, ad_whatsapp) inject the same IntakeService without a
duplicate-provider error. The Channel is a call-site arg, not a DI singleton.
"""

from __future__ import annotations

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from libs.ad_intake import AdIntakeRepo, AdIntakeRepository, IntakeService


class AdIntakeProvider(Provider):
    @provide(scope=Scope.APP)
    def repo(self, pool: asyncpg.Pool) -> AnyOf[AdIntakeRepository, AdIntakeRepo]:
        return AdIntakeRepository(pool)

    @provide(scope=Scope.APP)
    def intake_service(self, repo: AdIntakeRepo) -> IntakeService:
        return IntakeService(repo)
```

- [ ] **Step 4: Register it in `get_libs_providers()`**

Edit `libs/providers/__init__.py`:

```python
"""Shared infrastructure providers for all bots."""

from dishka import Provider

from libs.providers.ad_intake import AdIntakeProvider
from libs.providers.infra import InfraProvider


def get_libs_providers() -> list[Provider]:
    """Shared infrastructure providers for all bots."""
    return [InfraProvider(), AdIntakeProvider()]
```

- [ ] **Step 5: Slim the ad_telegram provider to session-only**

Replace `ad_telegram/providers/ad_intake.py`:

```python
"""Dishka wiring for the Telegram ad form's Redis session (APP scope).

The intake core (IntakeService + AdIntakeRepo) is provided from
libs.providers.ad_intake (E2). This adapter owns only its form session store.
"""

from __future__ import annotations

import redis.asyncio as redis
from dishka import Provider, Scope, provide

from ad_telegram.repositories.redis_ad_session import RedisAdSession


class AdSessionProvider(Provider):
    @provide(scope=Scope.APP)
    def session(self, r: redis.Redis) -> RedisAdSession:
        return RedisAdSession(r)
```

- [ ] **Step 6: Rename + rewrite the ad_telegram provider test**

```bash
git mv tests/ad_telegram/providers/test_ad_intake_provider.py \
       tests/ad_telegram/providers/test_ad_session_provider.py
```

Rewrite it to assert only `RedisAdSession` resolves from `AdSessionProvider`:

```python
"""AdSessionProvider resolves the Redis ad-form session."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
import redis.asyncio as redis
from dishka import Provider, Scope, make_async_container, provide

from ad_telegram.providers.ad_intake import AdSessionProvider
from ad_telegram.repositories.redis_ad_session import RedisAdSession


class _RedisStub(Provider):
    scope = Scope.APP

    @provide
    def redis(self) -> redis.Redis:
        return AsyncMock(spec=redis.Redis)


@pytest.mark.asyncio
async def test_resolves_session() -> None:
    container = make_async_container(_RedisStub(), AdSessionProvider())
    try:
        assert isinstance(await container.get(RedisAdSession), RedisAdSession)
    finally:
        await container.close()
```

- [ ] **Step 7: Verify no duplicate-provider error in the real container + e2e**

Run: `pytest tests/libs/ad_intake/ tests/ad_telegram/ -q`
Expected: PASS — including `tests/ad_telegram/scenarios/test_e2e_intake.py` (the e2e conftest's `get_libs_providers()` now also supplies the libs `AdIntakeProvider`; `_filter_providers` does NOT drop it, so the real `IntakeService` resolves). The main `make_async_container` composes `get_libs_providers()` + `get_ad_providers()`; `get_ad_providers()` now auto-discovers only `AdSessionProvider`, so `IntakeService`/`AdIntakeRepo` are provided exactly once.

- [ ] **Step 8: Smoke-check the app container builds**

Run: `python -c "import asyncio; from main import create_app"` (import-only smoke — does not boot). Then run the broader e2e harness if touched: `pytest tests/mock_server/ -q -k "intake or ad" || true` to confirm `e2e_harness._filter_providers` still composes (it keeps `AdIntakeProvider`).

Expected: no Dishka `NoFactoryError` / duplicate-provider error.

- [ ] **Step 9: Commit**

```bash
git add libs/providers ad_telegram tests/libs/ad_intake tests/ad_telegram
git commit -m "refactor(ad_intake): provide IntakeService/AdIntakeRepo once from libs (E2), session-only ad_telegram provider"
```

---

## Task 6: Drift-lock — `libs/ad_intake` imports no feature project

**Files:**
- Test: `tests/libs/ad_intake/test_no_cross_project_imports.py`

- [ ] **Step 1: Write the drift-lock test**

Create `tests/libs/ad_intake/test_no_cross_project_imports.py`:

```python
"""Drift-lock: the shared intake core imports no feature project."""

from __future__ import annotations

import re
from pathlib import Path

import libs.ad_intake as core

_FORBIDDEN = re.compile(
    r"^\s*(?:from|import)\s+(call_bot|potential|qa|ad_telegram|ad_whatsapp)\b",
    re.MULTILINE,
)


def test_ad_intake_core_has_no_cross_project_imports() -> None:
    assert core.__file__ is not None
    root = Path(core.__file__).parent
    offenders: list[str] = []
    for path in root.rglob("*.py"):
        if _FORBIDDEN.search(path.read_text(encoding="utf-8")):
            offenders.append(str(path.relative_to(root)))
    assert offenders == [], (
        f"libs/ad_intake must import only libs/ + stdlib — offenders: {offenders}"
    )
```

- [ ] **Step 2: Run it**

Run: `pytest tests/libs/ad_intake/test_no_cross_project_imports.py -q`
Expected: PASS (the moved core imports only `libs.*` + asyncpg/structlog/stdlib).

- [ ] **Step 3: Run the full default suite (regression gate)**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/ad_telegram/ -q`
Expected: PASS. Confirm `tests/ad_telegram/test_boundaries_drift.py` (ad_telegram has no cross-project imports) is still green — `ad_telegram` now imports `libs.ad_intake` (allowed) and nothing from `call_bot`/`potential`/`qa`.

- [ ] **Step 4: Commit**

```bash
git add tests/libs/ad_intake/test_no_cross_project_imports.py
git commit -m "test(ad_intake): drift-lock — shared core imports no feature project"
```

---

## Task 7: FINAL — spec sync (docs/potential manner)

W1 changes NO manager-facing behaviour (Telegram passes `has_ad=True`; the `skipped` no-op branch is unreachable from the form). So the **manager spec** stays behaviour-identical; the **system twin** is rewritten to document the new shared-core architecture — following the `docs/potential` two-file pattern (clean flat manager spec + rich `system/` technical twin). Re-review BOTH per the dev-plan cycle.

**Files:**
- Modify: `docs/ad_telegram/system/ad-intake.md` (point file paths at `libs/ad_intake/*`; add the shared-core architecture section)
- Verify (touch only if drift found): `docs/ad_telegram/ad-intake.md` (manager spec — must contain NO code/path/column names; confirm still accurate)

- [ ] **Step 1: Re-review the manager spec for drift**

Read `docs/ad_telegram/ad-intake.md` end-to-end. Confirm it describes the public form behaviour with NO code/variable/DB-column names and that every outcome the woman can see is still accurate (welcome → 3 questions → confirm → submit → "already in work"/"created"/"named manager"). W1 changes none of these. If any code/path name leaked in earlier, remove it. Expected: no change needed.

- [ ] **Step 2: Rewrite the system twin to mirror docs/potential/system style**

Replace `docs/ad_telegram/system/ad-intake.md` with the version below (screens↔files table repointed to `libs/ad_intake/*`; new "Shared intake core" + "has_ad matrix" + "Round-robin" + "DI" + "Trash dedup" sections; keep the `has_uz_phone` + `parked`-dropped sections):

```markdown
# System — ad-intake (public Telegram lead form)

Technical twin of `docs/ad_telegram/ad-intake.md`. The dedup/round-robin engine now lives in the SHARED `libs/ad_intake/` core (W1, 2026-05-31); `ad_telegram/` is a thin adapter. Cross-project rule: `ad_telegram` and `libs/ad_intake` import only `libs/`.

## Screens ↔ files

| Surface | File |
|---|---|
| Public router + handlers (welcome, 3 questions, confirm, submit) | `ad_telegram/features/intake/handlers.py` |
| Telegram channel descriptor | `ad_telegram/channel.py` (`TELEGRAM_CHANNEL`) |
| Form session (Redis anchors) | `ad_telegram/repositories/redis_ad_session.py` |
| Intake orchestration (dedup, round-robin, create/refresh/skip) | `libs/ad_intake/service.py` (`IntakeService.submit`) |
| Repo (find live / find trash / create / refresh / set-source / seats) | `libs/ad_intake/repo.py` |
| Repo Protocol (consumed boundary) | `libs/ad_intake/protocols.py` (`AdIntakeRepo`) |
| Value objects | `libs/ad_intake/models.py` |
| Round-robin strategy | `libs/ad_intake/round_robin.py` |
| Channel descriptor | `libs/ad_intake/channel.py` |
| DI (provided ONCE) | `libs/providers/ad_intake.py` (`AdIntakeProvider`) via `get_libs_providers()` |

## Shared intake core (`libs/ad_intake`)

Channel-agnostic. A `Channel(source, pool_flag_column, icon_emoji_id)` is a CALL-SITE arg (not a DI singleton) so one `IntakeService` serves every channel. Telegram = `Channel("telegram_ad", "receives_ad_leads", TELEGRAM_EMOJI_ID)`. (WhatsApp's channel + the `receives_whatsapp_ad_leads`/`receives_telegram_ad_leads` columns arrive in W2's migration 014; W1 ships no migration and uses the existing `receives_ad_leads`.)

## Submit flow — `IntakeService.submit(channel, telegram_id?, name?, age?, phone_e164, has_ad)`

`phone = normalize_phone(phone_e164)` (digits, no `+`); `dialable = has_uz_number([phone])`. One transaction; `has_ad` is the raise signal:

| Phone state | `has_ad=True` | `has_ad=False` |
|---|---|---|
| In work (`hot`/`warm`/`in_program`) | set source only → `already_assigned` | set source only → `already_assigned` |
| Obzvon stage (`new`/`assigned`/`called`/`blocked`) | refresh (rise to top) → `refreshed` | no-op → `skipped` |
| Archived (live row) | new заявка → `created` | no-op → `skipped` |
| Trashed (in `contacts_trash`, by phone) | new заявка → `created` | no-op → `skipped` |
| New phone (no live + no trash) | create → `created` | create → `created` |

Telegram always passes `has_ad=True`, so the `skipped` column is unreachable from the form — behaviour identical to pre-W1. The `skipped` no-op + trash branches exist for W2 (WhatsApp plain chat / re-click).

## Round-robin — per-pool, per-source

`_pick_seat`: pool A = active managers with `channel.pool_flag_column` true; fallback pool B = all active managers. Recency (`last_assigned_at`) is measured over `source = channel.source` ONLY, so Telegram and WhatsApp queues don't skew each other. `pool_flag_column` is whitelist-validated (`_POOL_FLAG_COLUMNS`) before it reaches the SQL — no raw interpolation (security.md §5).

## Trash dedup (E4)

A manager/Потенциальные archive moves a contact to `contacts_trash` (deleted from `contacts`), so the live lookup misses it. The core additionally checks `contact_phones_trash` by phone (index `idx_contact_phones_trash_phone`, migration 011) → trash + `has_ad` → new заявка; trash + no `has_ad` → `skipped` (a declined woman's plain message must not reopen calls). Gated by `has_ad`, so Telegram (always True) is unchanged. Archive reason needs no carry-over — the обзвон card shows it by phone.

## Dialability — `has_uz_phone` (Phase B)

The form only accepts a valid Uzbek mobile, so a Telegram ad lead is always dialable; it still routes through the shared primitive (`dialable = has_uz_number([phone])` → `create_ad_contact_on_conn(has_uz_phone=dialable)`). Same model as add-contact + the обзвон queue filter (`docs/call/system/contact-phones.md`). `assign_priority_batch` carries the `has_uz_phone = true` gate (migration 013).

## DI (E2)

`IntakeService` + `AdIntakeRepo` are provided ONCE from `libs/providers/ad_intake.py` (`get_libs_providers()`); `ad_telegram` supplies only `RedisAdSession`. This lets W2's `ad_whatsapp` inject the same `IntakeService` without a Dishka duplicate-provider error.

## Logging

`IntakeService.submit` emits (INFO, untruncated): `intake_submit_started` (channel_source, has_ad, dialable), then one decision event — `ad_lead_reapplied_assigned` / `ad_lead_duplicate_resurfaced` / `ad_lead_archived_resurfaced` / `ad_lead_trash_resurfaced` / `ad_lead_skipped_no_signal` — plus `ad_lead_created` + `round_robin_assigned` (repo) on create, then `intake_submit_completed` (kind, contact_id). The Telegram adapter additionally logs `ad_lead_started` / `ad_lead_submitted` (handlers).

## W2 (WhatsApp) — `parked` status DROPPED

Foreign numbers are excluded from обзвон by `has_uz_phone=false` (migration 013), NOT a `parked` status. WhatsApp intake (W2) writes phones through the SAME `has_uz_phone` path. W2 adds: migration 014 (pool columns), `WHATSAPP` in `AD_SOURCES`, the WhatsApp `Channel`, the webhook, and a `receives_whatsapp_ad_leads` whitelist entry.

## Cross-links

`docs/ad_telegram/ad-intake.md` (manager view), `docs/call/system/contact-phones.md` (dialability + queue filter), `docs/call/system/batch-distribution.md` (`assign_priority_batch`). Umbrella: `docs/plans/2026-05-31-ad-whatsapp-intake-design.md`.
```

- [ ] **Step 3: Verify the docs drift-lock + suite**

Run: `pytest tests/libs/docs/ -q` (the Cyrillic-outside-RU/UZ-tables drift-lock — the system twin is English prose; the `«new заявка»`/`«привет»`-style words are absent, only Latin + emoji). If a Cyrillic token trips it, rephrase to English (the system twin must be English per CLAUDE.md). Then run the full default suite once more: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/ad_telegram/ -q`.
Expected: PASS.

> The system twin above uses `заявка`/`привет`-free English where possible, but status words like `new заявка` appear — if `tests/libs/docs/` forbids ANY Cyrillic in `system/`, replace `new заявка` → "new lead" and drop the parenthetical Russian. Confirm against the actual drift-lock scope before committing.

- [ ] **Step 4: Commit**

```bash
git add docs/ad_telegram
git commit -m "docs(ad_intake): system twin — shared libs/ad_intake core, has_ad matrix, trash dedup, DI"
```

---

## Self-review (run after writing all tasks)

**1. Spec coverage (design §2 In-scope → task):**
- New `libs/ad_intake/` package (service/round_robin/models/repo/protocols/channel) → Task 1 + Task 2 (channel).
- `submit()` gains `channel`, `has_ad`, optional `name`/`age` → Tasks 2, 3, 4.
- `has_ad` branch matrix (new/obzvon/archived/in-work) → Task 3.
- Trash-by-phone shared dedup gated by `has_ad` → Task 3.
- Round-robin per-pool-flag (whitelist) + per-source recency → Task 2.
- E1 (Telegram column = `receives_ad_leads`, no migration) → Task 2 Step 3 whitelist + `ad_telegram/channel.py`.
- E2 (single libs Dishka provider) → Task 5.
- `ad_telegram` thin adapter (imports → libs, pass channel/has_ad/name/age) → Tasks 1, 2, 3.
- Re-home tests + has_ad matrix + round-robin per-source + drift-lock → Tasks 1, 2, 3, 6.
- Spec sync (§6 — no NEW user spec; refresh system twin) → Task 7.

**2. Placeholder scan:** No "TBD"/"add validation"/"similar to Task N" — every code step shows full code. Two explicit DECISIONS are inlined (Protocol stays in `protocols.py`, not merged into `repo.py`; `name`/`age` widened in Task 4 not Task 3) with rationale.

**3. Type consistency:** `submit(channel=…, telegram_id=…, name=…, age=…, phone_e164=…, has_ad=…)` keyword shape is identical across Tasks 2–4 and the adapter call (Task 3 Step 7). Repo seat methods `get_ad_receiver_seats_on_conn(conn, *, pool_flag_column, recency_source)` / `get_active_seats_on_conn(conn, *, recency_source)` match between `repo.py`, `protocols.py`, the service `_pick_seat`, and the repo tests. `find_trashed_contact_by_phone_on_conn -> int | None` consistent (protocol/repo/service/tests). `IntakeKind` includes `"skipped"` (Task 1) before it is used (Task 3).

**4. Open items resolved:**
- (Design §8 #1) Re-home vs re-point → **re-home** unit tests to `tests/libs/ad_intake/` (mirror source, testing.md §17); keep adapter/e2e tests in `tests/ad_telegram/` with repointed imports.
- (Design §8 #2) Repo pool-query shape → **whitelist-validated column** (`_POOL_FLAG_COLUMNS`) + bound `$1` recency source — simplest path that keeps SQL parameterised and extends to W2 by adding one frozenset entry.

---

## Handoff (after Execute completes)

```
Phase ad_whatsapp W1 — continue with Post-work (clean session). Read:
- CLAUDE.md
- .claude/rules/development-plan.md (post-work order, END TO END)
- docs/plans/2026-05-31-ad-whatsapp-w1-libs-core.md (this plan)

Done so far: W1 executed — intake core moved to libs/ad_intake (Channel + has_ad + trash dedup + optional name/age), DI provided once from libs, ad_telegram is a thin adapter, tests re-homed + matrix + drift-lock green, system twin refreshed.
Next: /lint → /test-quality → /audit → /pr-review-toolkit:review-pr → /commit (strict order, no parallel; subagents ONLY in review-pr).
Watch out for: the e2e harness duplicate-provider check (Task 5 Step 7-8); the docs drift-lock Cyrillic-in-system rule (Task 7 Step 3); mypy on the nullable name/age widening.
```
