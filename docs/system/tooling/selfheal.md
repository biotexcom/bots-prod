# System — selfheal (the estate repair machine)
Technical twin of the selfheal machine: the DB it reasons over, the Saturday run, the doors that gate it. Source of truth: `tooling/selfheal/` code + `tooling/selfheal/db/migrations/001_init.sql`.
Cross-links: `.claude/rules/selfheal.md` (the ruler — what "broken" means), `.claude/skills/harden-skill/` (the repair spine).

## What it is
The estate — rules, skills, commands, hooks, brains, packages, memories — rots: a rule
cites a file that moved, a skill promises what nothing checks, a plugin drifts behind its
marketplace. The selfheal machine finds that rot mechanically, queues it as repairs, and
once a week tries to fix it under hard limits. Every mechanical guarantee lives in Python,
never in a model's compliance: models only propose diffs and verdicts.

Today the **doors are closed** — the machine observes, queues and reports, but repairs
nothing autonomously. Only the owner reopens them.

## Screens ↔ files
The machine has no UI; its surfaces are a CLI, a systemd timer, and DB rows.

| Surface | File · symbol |
|---|---|
| Saturday run (entry point) | `tooling/selfheal/engine/conductor.py::run_conductor` |
| Run order for one Saturday | `tooling/selfheal/engine/conductor.py::_run_workload` |
| Post-run evidence keeping | `tooling/selfheal/engine/conductor.py::_close_out` |
| Journal one observation (CLI) | `tooling/selfheal/journal.py::_main` |
| Rot detection | `tooling/selfheal/checker.py::run_checker` |
| Package/memory registry + drift | `tooling/selfheal/packages.py::refresh_package_registry`, `::propose_updates` |
| Session mining → metrics | `tooling/selfheal/miner.py::mine_window` |
| Outcome stamps + veto demotion | `tooling/selfheal/retro.py::stamp_outcomes`, `::demote_veto_patterns` |
| Records archive + DB dump | `tooling/selfheal/archive.py::archive_open_repair_records`, `::dump_selfheal_db` |
| The only DB writer | `tooling/selfheal/store.py::SelfhealStore` |
| Frozen limits | `tooling/selfheal/engine/limits.py::EngineLimits` |
| Weekly trigger | `tooling/selfheal/systemd/selfheal-saturday.timer` |

## The database — six tables
Database `selfheal` (separate from the bot's). Schema: `tooling/selfheal/db/migrations/001_init.sql`.
Time is **UTC end-to-end** (D25); only the systemd trigger is 03:00 Europe/Kyiv.

### `artifacts` — the estate passport, one row per artifact
| Column | Meaning |
|---|---|
| `path` | Identity. A repo path, or the synthetic key `package:<plugin-id>` / `package:claude-code-cli` for packages, or an absolute path for memories. Unique among live rows (`idx_artifacts_live_path`). |
| `world` | `dev` (this repo's estate) or `prod` (bot-facing brains). |
| `kind` | `brain` · `rule` · `skill` · `command` · `hook` · `package` · `memory`. |
| `category`, `subject` | Free-text grouping and the human name. |
| `verified_version`, `verified_at` | The passport: what was checked and when. `verified_at IS NULL` = unpassported (counted, never TTL-checked). |
| `truth_sources` | The sources a re-verification must read. |
| `rot_speed`, `rot_ttl_days` | The rot clock. Defaults when `rot_ttl_days` is NULL: fast 30 · medium 90 · slow 180 days (`checker.py::DEFAULT_TTL_DAYS`). |
| `has_guard`, `has_battery`, `has_probe_bank` | Whether a mechanical check stands behind its promises. |
| `importance`, `owner_pinned` | `critical`/`normal`; a pinned artifact is the owner's. |
| `invocations`, `last_used_at` | Usage, fed by the miner (`store.py::touch_artifact_usage`). `last_used_at` only moves forward. |
| `valid_from`, `invalid_at` | Row lifetime. A row younger than 14 days is inside the checker's newborn grace. |

### `runs` — one row per conductor pass
`run_type` · `triggered_by` · `started_at`/`finished_at` · `status` (`running` → `completed` ·
`failed` · `timeout` · `budget_stop`) · `session_id` · the **honest remainder**
`planned`/`done`/`skipped` · `limit_hit` (`time`/`budget`/`attempts`) · `tokens`/`cost_usd`
(the WHOLE run) · `meta` (`doors`, `breaker_tripped`, `works_cost_usd`, `demoted`, and each
work's `<work>_session_id`).

### `repairs` — the queue and its history
`artifact_id` · `found_by` (`collision`/`self_review`/`checker`/`owner`) · `repair_class` ·
`provenance` (`owner`/`own_session`/`third_party_text`) · `red_evidence` (the reproducible
proof) · `source_session` · `probe` (registered at trip time) · `action`/`commit_sha`/`edits` ·
`attempts` · `verifier_model`/`verdict`/`green_tier` (`fact`/`model_opinion`) ·
`provisional_until_uses` · `status` (`open` · `fixed` · `owner_reviewed` · `reverted` ·
`waiting` · `proposal`) · `outcome` (`holding`/`recurred`) · `tokens`/`cost_usd`/`run_id` ·
`meta`. **`meta.seed_key` is uniquely indexed** (`idx_repairs_seed_key`) — that is what makes
every seeding, migration and detection rerunnable without duplicates.

### `package_updates` — the D23 update ledger
`package` · `from_version`/`to_version` · `from_sha`/`to_sha` · `verified_by` (the smoke test)
· `outcome` (`held`/`rolled_back`) · `happened_at` · `run_id` · `meta`.

### `metrics` — the numbers the goal function reads
`recorded_at` · `scope` (`session`/`artifact`/`estate`) · `name` · `value` · `meta`.
Live names: `stage_output_tokens`, `stage_fresh_input_tokens`, `stage_wall_seconds`,
`skill_run` (miner) · `rot_score`, `passport_missing` (checker) · `repeated_lookup` (miner,
the knowledge-hole signal) · `checkup_unused` (the `/checkup` work).

### `state` — the machine's switches
`key` → `value` (+ `reason`, `changed_by`, `changed_at`). The one that matters is
`doors`.

## Doors and the circuit breaker
`state.doors` gates the repair loop AND the package auto-apply lane. While it is `closed`,
the machine only observes, queues and proposes (`conductor.py::_run_workload`).

The machine **closes the doors on itself** when a decoy passes: a deliberately empty
"repair" that a verifier accepts proves the verifier is rubber-stamping, so the controller
itself is broken (`conductor.py` close-out → `decoys.py::evaluate_decoys`, D27.1). Decoy
evaluation runs on EVERY exit path, including a timeout or a crash.

**Reopening is the OWNER's alone** — no code path opens the doors.

## The repair cycle (D20)
An artifact trips (a session collides with it, a self-review names it, or the Saturday
checker finds it) → a `repairs` row with reproducible RED evidence and a probe registered at
trip time → the conductor leases it, runs a fixer in an isolated worktree under the model
ladder → a FRESH zero-context verifier that never was the fixer reruns the probe and answers
green/red → green merges one-at-a-time into master and the row is `fixed`; two reds demote it
back to the queue → 30 quiet days later the retro stamps it `holding`, or a revert/recurrence
stamps it `recurred`. Nobody grades their own repair.

## Frozen limits (D22)
Owner-set, changed only via an evidenced retro — `tooling/selfheal/engine/limits.py`, pinned
by `tests/tooling/selfheal/engine/test_limits.py`:

| Limit | Value |
|---|---|
| `concurrent_fixers` / ceiling | 4 / 6 (structurally enforced in `__post_init__`) |
| `repairs_per_run` | 12 |
| `attempts_per_repair` | 2 |
| `run_wall_clock_s` | 3 h |
| `run_budget_usd` | $10 |
| `max_turns_per_session` | 150 |

Engineering defaults below that line are NOT owner-pinned: decoys per run, the fixer/verifier
timeouts, and the per-work caps (retro $8 · mock-sync $3 · checkup $2).

## Split accounting
`run_budget_usd` ($10) meters the **repair loop only**. The Saturday works spend is recorded
ON TOP and shown separately: `_Tally.cost_usd` is the repair loop, `_Tally.works_cost_usd` the
works, and the run row carries the sum in `cost_usd` with the works share in
`meta.works_cost_usd` (`conductor.py::_Tally`). A costly retro therefore never halves
Saturday's repair capacity.

## The Saturday run, in order
`conductor.py::_run_workload`, then `_run_with_pool`'s close-out:

1. **Estate refresh** — re-seed the artifact registry (`seed_estate.py`).
2. **Packages + memories** — passport rows for every plugin, the CLI itself and every memory
   file; marketplace drift becomes owner-review proposals. Auto-apply exists but requires
   open doors AND the official marketplace (`packages.py`).
3. **Rot checker** — TTL expiry + symbol drift, 14-day newborn grace, artifacts with
   unfinished repairs skipped (`checker.py`).
4. **Living miner** — the trailing 8-day window of session records → metrics, usage counters
   and repeated-lookup signals; the machine's own sessions are filtered out (`miner.py`).
5. **Works (LLM, `--skip-works` disables)** — retro (Opus) → mock-sync (Sonnet) → checkup
   (Sonnet). Each is READ-ONLY and returns a JSON array; the conductor, which holds the DB
   rights, writes the rows (`launchers.py` + `conductor.py::_run_works`).
6. **Deterministic retro** — outcome stamps and veto-pattern demotion proposals (`retro.py`).
7. **Doors + owner-claim gates** — stop here unless the doors are open and the owner is not
   working in the checkout.
8. **Decoys, then the repair loop** — under every limit above.
9. **Close-out (after the run row is closed)** — archive the transcripts of unfinished
   repairs, dump the DB, prune to the newest 8 dumps. Each guarded on its own: a backup
   failure can never rewrite an honest run row.

## Journaling an observation
Any session that trips over a broken instruction records it — the markdown accumulator died
in phase 4 and this is its replacement:

```bash
uv run python -m tooling.selfheal.journal \
  --trigger rule-gap --evidence "what broke, self-contained" \
  [--artifact .claude/rules/x.md] [--class <slug>]
```

Triggers (`--help` lists them with their meaning): `rule-unclear` · `rule-gap` ·
`rule-conflict` · `gate-friction` · `third-repeat` · `plan-blindspot` · `owner-correction` ·
`doc-miss` · `out-of-scope-idea`. The row lands as `status='proposal'`; journaling the same
thing twice is a no-op (`journal.py::build_seed` hashes trigger+evidence into the seed key).

## For the owner
Copy-ready commands. Everything below is `psql -d selfheal`.

**See what Saturday did:**
```bash
psql -d selfheal -c "SELECT id, started_at, status, planned, done, skipped, cost_usd,
  meta->>'works_cost_usd' AS works FROM runs ORDER BY id DESC LIMIT 1"
```

**What it repaired in that run** (put the run id in):
```bash
psql -d selfheal -c "SELECT id, repair_class, status, verdict, commit_sha
  FROM repairs WHERE run_id = <run_id> ORDER BY id"
```

**What is waiting for your word:**
```bash
psql -d selfheal -c "SELECT id, repair_class, left(red_evidence, 160) AS evidence
  FROM repairs WHERE status = 'proposal' ORDER BY found_at DESC"
```

**Veto a repair the machine made** — revert the commit, then say so in the DB:
```bash
git revert <commit_sha>
psql -d selfheal -c "UPDATE repairs SET status = 'reverted', updated_at = now()
  WHERE id = <repair_id>"
```
Two reverts of the same `repair_class` make the machine propose demoting the rule behind it.

**Open the doors** (only you can; say it in any session, or run it yourself):
```bash
psql -d selfheal -c "UPDATE state SET value = 'open', reason = 'owner opened them',
  changed_by = 'owner', changed_at = now() WHERE key = 'doors'"
```

**Close them again** — same command with `'closed'`. To check the current state:
```bash
psql -d selfheal -c "SELECT key, value, reason, changed_by, changed_at FROM state"
```

**Run a Saturday pass by hand** (`--skip-works` = no LLM spend at all):
```bash
uv run python -m tooling.selfheal.engine.conductor --run-type manual --skip-works
```

## Files
- Engine: `tooling/selfheal/engine/` — `conductor.py` · `launchers.py` · `limits.py` ·
  `claude_proc.py` · `repair_queue.py` · `decoys.py` · `interlocks.py` · `worktrees.py`
- Modules: `tooling/selfheal/` — `store.py` · `model.py` · `sanitize.py` · `checker.py` ·
  `packages.py` · `miner.py` · `retro.py` · `archive.py` · `journal.py` ·
  `migrate_observations.py` · `seed_estate.py` · `seed_repairs.py` · `backfill_metrics.py`
- Schema: `tooling/selfheal/db/migrations/001_init.sql`
- Trigger: `tooling/selfheal/systemd/selfheal-saturday.{timer,service}`
- Guards: `tests/test_selfheal_guards.py` · `tests/tooling/selfheal/`
- Cross-links: `.claude/rules/selfheal.md` (the ruler + the doors table) ·
  `.claude/skills/harden-skill/` (the repair spine) · `.claude/rules/agent-models.md`
  (the D26 model ladder)
