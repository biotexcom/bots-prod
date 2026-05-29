# Migration ordering fix — design

**Status:** designed (not implemented)
**Date:** 2026-05-29
**Severity:** latent bug — only fires on a *fresh/empty* database (new server, recreated DB). The current production DB is already fixed by hand and is NOT affected.

## Problem (what actually happened)

On the 2026-05-29 deploy the `api` container crash-looped at startup:

```
asyncpg.exceptions.UndefinedTableError: relation "call_bot.candidate_events" does not exist
File "db/migrate.py", line 91, in run_migrations
  -> failing file: call_bot/005_archive_preserve_id.sql
```

`run_migrations` (`db/migrate.py`) applies migrations **one namespace folder at a time, in dict order**:

```python
MIGRATION_NAMESPACES = {
    "call_bot":  .../call_bot,    # applied fully first (001 → 006)
    "potential": .../potential,   # applied only after ALL of call_bot
}
```

But the dependencies between the two folders are **interleaved**, not folder-ordered:

| Migration | Needs | Provided by |
|---|---|---|
| `potential/001_init.sql` | table `call_bot.contacts` (does `ALTER TABLE call_bot.contacts` + FK `REFERENCES call_bot.contacts`) | `call_bot/001_init.sql` |
| `call_bot/005_archive_preserve_id.sql` | table `call_bot.candidate_events` (line `WHERE conrelid = 'call_bot.candidate_events'::regclass`) | `potential/001_init.sql` |

Required actual order:

```
call_bot 001–004   (creates contacts)
   ↓
potential 001      (creates candidate_events; depends on contacts)
   ↓
call_bot 005–006   (depend on candidate_events)
```

The runner instead does `call_bot 001–006` THEN `potential 001`, so on an empty DB it reaches `call_bot/005` while `candidate_events` does not exist yet → crash. `potential/001` never runs because the process dies first.

### Why it never showed up before

Local/dev and the old prod already had `candidate_events` from the **earlier incremental** `potential` migrations (later squashed into a single `potential/001_init.sql`). Only a truly empty DB exercises the squashed ordering, which is why it first appeared on this deploy.

## Why "just swap the two folders" does NOT work

The dependency runs **both ways**:
- `potential/001` → needs `call_bot/001` (contacts) → so `call_bot` must come first.
- `call_bot/005` → needs `potential/001` (candidate_events) → so `potential` must come first.

No whole-folder ordering satisfies both. The fix must break the cross-folder coupling, not reorder folders.

## Options considered

### Option A — make `call_bot/005` tolerant of a missing table (CHOSEN)
Guard the `candidate_events` access in `005` with `to_regclass(...) IS NOT NULL` (or a `DO $$ IF to_regclass(...) ... $$` block). On an empty DB, `005` simply skips the FK-drop / index that target `candidate_events`; `potential/001` later creates the table fully formed, and the index/FK-drop in `005` is idempotent on a re-run anyway.

- **Pros:** smallest change; only edits one SQL file; idempotent; does not touch the runner; cannot affect the already-migrated prod (the guarded blocks are no-ops there because the table exists and the work is already done).
- **Cons:** the dependency stays implicit (005 silently no-ops a piece on first run); needs a comment explaining why.

### Option B — single global ordered sequence in the runner
Replace the per-namespace loop with one explicit cross-namespace ordering list (e.g. `call_bot/001..004`, `potential/001`, `call_bot/005..006`).

- **Pros:** dependency becomes explicit and centralized.
- **Cons:** larger change to `migrate.py`; must keep the `(namespace, filename)` tracking semantics intact; higher regression risk on the one piece that gates every startup.

### Option C — move `candidate_events` creation into `call_bot` before 005
Add a new `call_bot` migration that creates `candidate_events` ahead of 005, and make `potential/001` only `CREATE TABLE IF NOT EXISTS`.

- **Pros:** dependency disappears (table exists before any consumer).
- **Cons:** duplicates the table DDL across two namespaces; risk of the two definitions drifting; muddies the call_bot/potential split.

**Decision: Option A.** Minimal, idempotent, runner untouched, zero risk to current prod.

## Scope / files affected

- `db/migrations/call_bot/005_archive_preserve_id.sql` — wrap the two `candidate_events`-touching blocks (the FK-drop `DO $$...$$` and `CREATE INDEX idx_events_finalized`) in a `to_regclass('call_bot.candidate_events') IS NOT NULL` guard.
- `tests/` — add a **fresh-DB migration test**: run `run_migrations` against a brand-new empty schema and assert it completes and `candidate_events` + all `call_bot` objects exist. This is the regression lock that would have caught today's failure.
- NO change to `db/migrate.py`.
- NO new SQL files (keeps `applied_migrations` history stable).

## Invariants / correctness

- **Idempotent:** guards use `IF NOT EXISTS` / `to_regclass` checks; safe to re-run on prod where everything already exists.
- **Backwards-compatible:** on the current prod DB the guarded blocks are no-ops (table present, work already applied via the manual recovery). `applied_migrations` already lists all 7 rows, so the runner will not re-run anything there.
- **Fresh DB:** `call_bot/005` skips the candidate_events bits → no crash; `potential/001` creates the table; the skipped index is created by potential or by an idempotent re-statement (to be decided in the plan — likely move `idx_events_finalized` into `potential/001` since that's where the table lives).

## Pre-mortem

- *Risk:* moving `idx_events_finalized` location changes which migration "owns" it. Mitigation: `CREATE INDEX IF NOT EXISTS` is idempotent; the test on a fresh DB verifies the index exists at the end regardless of owner.
- *Risk:* someone re-runs on prod and the guard mis-evaluates. Mitigation: `to_regclass` returns non-null on prod (table exists) → original behaviour preserved.
- *Risk:* assign_batch function body references candidate_events — but that's `CREATE OR REPLACE FUNCTION` (just stores the definition, does not execute the query at migration time), so it does NOT need the table to exist. Only the `DO $$` FK-drop and the partial index touch the table at apply time. Confirmed: only those two blocks need guarding.

## Next steps (cycle)

1. **Plan** — `superpowers:writing-plans` → `docs/plans/2026-05-29-migration-ordering-fix.md` with TDD steps (write fresh-DB test first → it fails → guard 005 → it passes).
2. **Execute** — apply, run fresh-DB test + full suite.
3. **Post-work** — `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`.
4. Deploy is a normal `master → main`; current prod is unaffected (already migrated), so no manual DB step needed there.
