# ClaudePool — per-pool Claude concurrency (MED0 D1)

System reference for the injected concurrency primitive that caps the Claude CLI
fleet. Shipped in MED0 (medtrack foundation); behaviour-preserving.

## Files
- `libs/llm/engine/claude_pool.py` — `ClaudePool` value object + module constants.
- `libs/llm/engine/claude_process_manager.py` — consumes a `ClaudePool` (the swap).
- `libs/providers/claude_pools.py` — `ClaudePoolProvider` exposes `DEFAULT_POOL`.

## Public API
- `ClaudePool(name: str, _sem: asyncio.Semaphore)` — frozen, slotted value
  object. `name` is a log field + DI discriminator; `_sem` is the one bounded
  semaphore shared by every manager on this pool.
- `DEFAULT_CONCURRENCY: int = 2` — the per-pool cap.
- `DEFAULT_POOL: ClaudePool = ClaudePool("default", asyncio.Semaphore(2))` — the
  single shared default pool.

## Why per-instance, not a module global
Each CLI question spawns a ~200–400 MB process inside the api container's 2 GiB
cgroup, so the fleet must be bounded. The old `_QUERY_SEMAPHORE` module global
capped ALL surfaces together — a lab/doctor bulk `read_file` sweep would starve
the manager-facing normalizer. Lifting the semaphore into an injected value
object (one pool per surface group) isolates the surfaces AND makes serialization
unit-testable without touching module state.

## The engine swap (behaviour-preserving)
`ClaudeProcessManager.__init__` gained `pool: ClaudePool = DEFAULT_POOL`; `send()`
acquires `self._pool._sem` instead of the deleted module global. Because every
existing caller (qa, normalizer providers, tests) omits the argument, they all
share the ONE `DEFAULT_POOL` semaphore — identical to the old global (same cap of
2). The `claude_process_started` log gained a `pool=<name>` field.

## Pools today
- `default` (cap 2) — every current caller (QA assistant + both normalizer tiers).
- `lab` (cap 2) — a distinct `Semaphore(2)` built INSIDE `DocumentReaderProvider`
  and handed to the DOCUMENT_READER manager, so bulk document reads never starve
  the default pool. It is NOT a standalone injectable (decision §0.4, option b):
  Dishka cannot key two values of the same type without extra machinery, so MED0
  exposes only `DEFAULT_POOL` as an injectable `ClaudePool`. A later phase that
  needs the lab pool on its own adds a thin `LabPool(ClaudePool)` subclass.

## How a surface picks its pool
A `SurfaceConfig` row (see `surfaces.md`) carries `pool`; the provider that builds
that surface's `ClaudeProcessManager` passes `pool=cfg.pool`.

## Tests
`tests/libs/llm/engine/test_claude_pool.py` — frozen, cap, same-pool serialization
under a barrier, two-pools-run-concurrently. The engine regression
(`tests/libs/llm/engine/test_claude_process_manager.py`) proves the default stays
the shared singleton and an injected pool overrides it.
