# Architecture — monorepo invariants
- **Async** — `asyncio.gather` / `TaskGroup`; heavy work via `fire_and_forget_*`; trainee MUST NOT wait >500ms for any UI response.
- **State** — every per-user / per-session state lives in Redis; a bot restart MUST NOT lose any in-progress flow. Only truly process-local state (asyncio.Task strong-reference sets, lossy TTLCaches with acceptable post-restart cache miss) may live in memory.
- **Monorepo boundaries** — cross-project imports (`call_bot` ↔ `potential` ↔ `qa` ↔ `visa`) FORBIDDEN; shared → `libs/` (drift-locked).
- **DRY** — extract duplication (in-project → `common/`; across → `libs/`; rule of three).
- **Architecture up front** — scalable patterns from the start, NO speculative abstraction (YAGNI). Stack LOCKED: modular monolith, layered via Dishka, in-process — NO microservices / broker / CQRS without sign-off.
