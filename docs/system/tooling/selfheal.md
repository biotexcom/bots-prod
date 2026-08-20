# System — selfheal (the estate repair machine)
Technical twin of the selfheal machine: the DB it reasons over, the Saturday run, the doors that gate it. Source of truth: `tooling/selfheal/` code + `tooling/selfheal/db/migrations/`.
Cross-links: `.claude/rules/selfheal.md` (the ruler — what "broken" means), `.claude/skills/harden-skill/` (the repair spine).

## What it is
The estate — rules, skills, commands, hooks, brains, packages, memories — rots: a rule
cites a file that moved, a skill promises what nothing checks, a plugin drifts behind its
marketplace. The selfheal machine finds that rot mechanically, queues it as repairs, and
once a week tries to fix it under hard limits. Every mechanical guarantee lives in Python,
never in a model's compliance: models only propose diffs and verdicts.

Since 2026-08-01 the **doors are open** and the trial runs are spent: green repairs land on
`master` under the limits below. The breaker can close them again on its own (two legs, both
mechanized — see «Doors and the circuit breaker»); REOPENING is the owner's alone.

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
| Home-skill lane | `tooling/selfheal/engine/home_estate.py::run_home_skill_repairs` |
| Home lane CLI (`--list` / `--audit`) | `tooling/selfheal/engine/home_estate.py::_main` |
| Current-versions fact sheet | `tooling/selfheal/versions.py::build_fact_sheet` |
| Backups + the lease witness | `tooling/selfheal/home_files.py` |
| f6 parked-findings backfill | `tooling/selfheal/seed_passport_findings.py::cluster_parked_findings` |

## The database — six tables
Database `selfheal` (separate from the bot's). Schema: `tooling/selfheal/db/migrations/` —
`001_init.sql`, then `002_f5a_expand.sql` (lifecycle columns + the `closed` status),
`003_f5a_contract.sql` (the three CHECK laws below), `004_f5a_null_holes.sql` (re-binds
the open/closed laws with explicit NOT NULL arms — a bare CHECK passes on NULL),
`005_decoy_status.sql` (the `decoy` terminal status), `006_tool_kind.sql` (the `tool`
artifact kind), `010_resolution_taxonomy.sql` (the `fixed_by_hand` close label + the
`resolved_by` actor column) and `009_artifact_parts.sql` (`artifacts.parent_id`, the part → head owner
reference).
Time is **UTC end-to-end** (D25); only the systemd trigger is 03:00 Europe/Kyiv.

### `artifacts` — the estate passport, one row per artifact
Grain: one row per artifact, and — since selfheal-f7a — one row per PART file as well.
A skill's `SKILL.md` is the HEAD row; every other markdown under it is a part row carrying
`parent_id` (139 today: 112 home + 27 repo, `seed_estate.py::_part_seeds`). Parts arrive
CLOCKLESS on purpose (`rot_speed IS NULL`) — a part whose volatile facts are pointers cannot
rot, so f7b sets each clock deliberately rather than by a blanket default. Precedence: the
part row wins; the head answers only for its own `SKILL.md` (`checker.py::_artifact_text`).
Prod skills (`ai/surfaces/qa-assistant/**`) get NO part rows — `door_brain` is closed, so a
prod part would be an artifact the machine may never repair.
| Column | Meaning |
|---|---|
| `path` | Identity. A repo path, or the synthetic key `package:<plugin-id>` / `package:claude-code-cli` for packages, or an absolute path for memories. Unique among live rows (`idx_artifacts_live_path`). |
| `world` | `dev` (this repo's estate) or `prod` (bot-facing brains). |
| `kind` | `brain` · `rule` · `skill` · `command` · `hook` · `package` · `memory` · `tool` (machine-auxiliary scripts under `tooling/**`, except `tooling/selfheal/**` itself). |
| `category`, `subject` | Free-text grouping and the human name. |
| `verified_version`, `verified_at` | The passport: what was checked and when. `verified_at IS NULL` = unpassported (counted, never TTL-checked). |
| `truth_sources` | The sources a re-verification must read. |
| `rot_speed`, `rot_ttl_days` | The rot clock. Defaults when `rot_ttl_days` is NULL: fast 30 · medium 90 · slow 180 days (`checker.py::DEFAULT_TTL_DAYS`). **NO clock ⇒ off the freshness regime entirely**: no TTL finding (`checker.py::_ttl_days` returns None) AND no passport audit (`checker.py::wants_passport_audit`). That one rule is what keeps 139 fresh part rows out of the audit queue and lets a command carry a passport whose CHECK is `selfheal-f10`'s. |
| `parent_id` | The part → head owner reference (`009_artifact_parts.sql`). NULL for everything that is not a part. The cascade lives in `seed_estate.py::sweep_vanished` — retiring a head invalidates its live parts in the same pass — NEVER in an `ON DELETE CASCADE` FK, because no registry row is ever DELETEd, so such an FK would read as done and never fire. `seed_estate.py::orphan_parts` is the explicit alternative for a head that is SUPERSEDED rather than retired. |
| `has_guard`, `has_battery`, `has_probe_bank` | Whether a mechanical check stands behind its promises. |
| `importance`, `owner_pinned` | `critical`/`normal`; a pinned artifact is the owner's. |
| `invocations`, `last_used_at` | Usage, fed by the miner (`store.py::touch_artifact_usage`). `last_used_at` only moves forward. |
| `valid_from`, `invalid_at` | Row lifetime. A row younger than 14 days is inside the checker's newborn grace. |

### `runs` — one row per conductor pass
`run_type` · `triggered_by` · `started_at`/`finished_at` · `status` (`running` → `completed` ·
`failed` · `timeout` · `budget_stop` · `deferred`) · `session_id` · `pid` + `heartbeat_at` (the
pair the startup janitor reaps a dead run by, migration 007) · the **honest remainder**
`planned`/`done`/`skipped` · `limit_hit` (`time`/`budget`/`attempts`/`env`) · `tokens`/`cost_usd`
(the WHOLE run) · `meta` (`doors`, `breaker_tripped`, `works_cost_usd`, `demoted`,
`deferred_reason`/`deferred_detail` on a deferred run, `failed_by` on a reaped one, and each
work's `<work>_session_id`).

### `repairs` — the queue and its history
`artifact_id` · `found_by` (`collision`/`self_review`/`checker`/`owner`) · `repair_class` ·
`provenance` (`owner`/`own_session`/`third_party_text`) · `red_evidence` (the reproducible
proof) · `source_session` · `probe` (registered at trip time) · `action` (the PRESCRIPTION —
what to do about it, written when the row is QUEUED and never overwritten) · `result_summary`
(the fixer's after-the-fact summary; it used to overwrite `action` and destroy the
prescription) · `commit_sha`/`edits` · `attempts` · `verifier_model`/`verdict`/`green_tier`
(`fact`/`model_opinion`) · `provisional_until_uses` · `status` (`open` · `fixed` · `reverted` ·
`waiting` · `proposal` · `closed` · `decoy`) · `close_label` (`became_task`/`rejected`/`obsolete`/
`fixed_by_hand` — the last means a commit really landed, by a HUMAN, outside the machine's own
pipeline: the only honest close for engine code the machine never repairs itself, migration `010`) +
`close_reason` (free text, MANDATORY) · `resolved_by` (`machine`/`human`/NULL — the ACTOR axis,
kept SEPARATE from the outcome per every mature tracker: Jira status-vs-resolution, GitHub
`state_reason`-vs-`actor`, PagerDuty's nullable `resolved_by`; written by the repair spine and
the package auto-update as `machine`, by a hand-fix close as `human`, never backfilled by
guessing) · `outcome` (`holding`/`recurred`) ·
`tokens`/`cost_usd`/`run_id` · `meta`. **`meta.seed_key` is uniquely indexed**
(`idx_repairs_seed_key`) — that is what makes every seeding, migration and detection
rerunnable without duplicates.

Three CHECK laws bind EVERY writer, `psql` sessions included (`003_f5a_contract.sql`,
NULL arms re-bound in `004_f5a_null_holes.sql`):

| Constraint | Law |
|---|---|
| `chk_repairs_status` | the seven statuses above. `owner_reviewed` is GONE: it was terminal, no queue read it and no code left it, so a consumed finding was indistinguishable from an accepted-but-never-built one (65 rows died there). |
| `chk_open_launchable` | `open` ⇒ non-empty `action` AND an `artifact_id` AND a probe starting `cmd: ` or `text: `. The DB cannot hold a row a run would fetch and put back. |
| `chk_closed_reasoned` | `closed` ⇒ a known `close_label` AND a non-empty `close_reason`. A label alone repeats the graveyard in miniature — these rows have no browsing UI, so the row IS the record. |

`meta` keys the machine writes: `hits` + `hit_days` + `evidence_log` (the friction counter) ·
`reported_at` (the chat report stamped it) · `battery_verdict` · `revert_reason` ·
`clustered_from` · `decoy` · and from the home lane: `passport_stamped` · `audit_model` ·
`audit_session_id` · `backup` (the snapshot a home fix can be rolled back from) · `escaped`
(the paths a lease violation touched).
Repair classes the machine itself queues: `rot_ttl_expired` · `rot_symbol_drift` (a cited
symbol no longer greps in its artifact — `checker.py::RotFinding.reason`) ·
`passport_missing` (an unpassported home skill) · `skill_content_stale` (its corrections) ·
`home_lease_violation` (urgent — a home fixer wrote outside its lease) ·
`home_restore_failed` (urgent — a home rollback failed, the live skill may be corrupted;
a HUMAN settles it, the loop never retries such a row).

### `package_updates` — the D23 update ledger
`package` · `from_version`/`to_version` · `from_sha`/`to_sha` · `verified_by` (the smoke test)
· `outcome` (`held`/`rolled_back`) · `happened_at` · `run_id` · `meta`.

### `metrics` — the numbers the goal function reads
`recorded_at` · `scope` (`session`/`artifact`/`estate`) · `name` · `value` · `meta`.
Live names: `stage_output_tokens`, `stage_fresh_input_tokens`, `stage_wall_seconds`,
`skill_run` (miner) · `rot_score`, `passport_missing` (checker) · `repeated_lookup` (miner,
the knowledge-hole signal) · `checkup_unused` (the `/checkup` work).

### `state` — the machine's switches
`key` → `value` (+ `reason`, `changed_by`, `changed_at`). Live keys: `doors` (the master
breaker), the eight per-kind `door_*` rows (below), `trial_runs_left` (D27.2) and
`report_pending_run` (the chat-report flag).

## Doors and the circuit breaker
Two levels. `state.doors` is the master BREAKER: while it is `closed` the machine only
observes, queues and proposes (`conductor.py::_run_workload`), and it also gates the package
auto-apply lane.

The breaker closes ITSELF on ONE leg, computed in the run's close-out and guarded so a
failure there can never mask the run's own outcome. It is still called `leg_b` in the code —
a name kept from when a `leg_a` stood beside it:
- **RETIRED 2026-08-17 — Leg A, the planted decoy.** A deliberately empty repair, meant to
  catch a verifier that green-lights nothing. It never caught one in 8 runs, while four of
  its "fake" defects turned out to be REAL — mutation testing's equivalent-mutant problem
  from the other side. `engine/decoys.py` is DELETED and nothing calls `evaluate_decoys`;
  `status='decoy'` survives only as a readable historic status (migration `005`). The judge
  canary was retired in the same ruling, for the same reason. Do not rebuild either without
  the owner's word (`.claude/rules/selfheal.md` §Circuit breaker; guard:
  `tests/test_selfheal_guards.py::test_the_breaker_has_exactly_one_leg`).
- **Leg B — quality failures.** `retro.py::breaker_leg_b` counts rows `reverted` OR stamped
  `recurred` in the trailing 7 days; at `BREAKER_QUALITY_FAILURES_7D` (3) the doors close with
  the counted repair ids in the reason. Recurrences of `skill_content_stale` / `rot_ttl_expired`
  (the world moving) and of `rot_symbol_drift` (an unreliable signal in both directions) are
  carved out; a REVERT always counts. The count is recorded as the `breaker_leg_b_count`
  metric on EVERY run, so the trend is readable before a trip
  (`conductor.py::_evaluate_breaker_leg_b`).

Under it sit eight PER-KIND doors, one `state` row each, seeded once by
`seed_estate.py::_seed_missing_doors` and never overwritten:

| `state` key | Value | Covers |
|---|---|---|
| `door_hook` | open | `.claude/hooks/*` — battery-gated (below) |
| `door_rule` · `door_skill` · `door_command` · `door_package` | open | the dev estate |
| `door_claude_md` | open | root `CLAUDE.md` (the dev brain) |
| `door_brain` | closed | every `world='prod'` artifact — brains, prod rules, prod skills |
| `door_memory` | closed | the owner's own notes |

`interlocks.py::door_key_for(kind, world)` maps an artifact to its door. It keys on BOTH:
`world='prod'` always resolves to `door_brain`, because the estate seeds prod rules and prod
skills under the DEV kinds and a kind-only map would open them through `door_rule`/`door_skill`.
An unknown or missing key reads as CLOSED. `settings.json` is not an artifact kind at all, so
no repair can ever declare it.

`repair_queue.py::split_ready` applies: launchable ⇐ artifact + parseable probe ∧ kind-door
open ∧ (kind='hook' ⇒ `has_battery`). Every skip carries a NAMED reason — `no_artifact` ·
`unparseable_probe` · `door_closed` · `no_battery` — logged one line each and counted into
run meta.

The machine **closes the doors on itself** on the quality leg above — three quality
failures inside the trailing 7 days (`conductor.py::_evaluate_breaker_leg_b`), evaluated on
every exit path including a timeout or a crash. The decoy leg that used to share this
paragraph was retired 2026-08-17 and its module is deleted.

**Reopening is the OWNER's alone** — no code path opens the doors.

## The repair cycle (D20)
An artifact trips (a session collides with it, a self-review names it, or the Saturday
checker finds it) → a `repairs` row with reproducible RED evidence and a probe registered at
trip time → the conductor leases it, runs a fixer in an isolated worktree under the model
ladder → a FRESH zero-context verifier that never was the fixer reruns the probe and answers
green/red → green merges one-at-a-time into master and the row is `fixed`; two reds demote it
back to the queue. Attempt 2 is shown the verifier's REJECTION REASON (capped, never the failed
diff — `launchers.py::_rejection_block`), in-run and across runs; re-equipping a parked row
strips the stored reason along with its reported stamp (`store.py::_EQUIP_REPAIR`) — a refusal
judged the OLD prescription, and the fresh one starts clean.
The loop is a READY QUEUE, not batched waves: `scheduler.py::run_ready_queue` hands each freed
worker the next row whose lease (declared path ∪ prescription grants,
`repair_queue.py::conflict_paths`) conflicts with nothing in flight, so one long repair no
longer idles the others. A repair whose processing CRASHES outside its recorded outcome (a
bug, a dead DB) is absorbed so the queue keeps draining, but it is counted
(`meta.crashed`) and the run closes `failed` — never a clean Saturday. An ENVIRONMENT
DEATH — the session died with zero tokens
(`claude_proc.py::is_env_death`) — consumes NO attempt and demotes nothing; the row's
`meta.env_deaths` counts it, four park it `waiting`, and two consecutive ones stop the run with
`limit_hit='env'` (`env_deaths.py::note_env_death`); a REAL outcome in EITHER lane (repo or
home) resets that consecutive count — the environment demonstrably lives
(`_Tally.note_real_outcome`). A `kind='hook'` repair carries two extra belts (below), and while
`state.trial_runs_left > 0` the merge target is a trial branch, not master → 30 quiet days later the retro stamps it `holding`, or a revert/recurrence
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
| `run_budget_usd` | $70 (owner 2026-08-04: run 18 proved 17 tasks fit in $43.87) |
| `max_turns_per_session` | 150 |
| `home_skill_repairs_per_run` | 8 (owner 2026-08-18 — was 4; per-part grain would push a full round past six months, which is the appearance of supervision) |
| `home_skill_budget_usd` | $8 (owner 2026-08-05, re-confirmed 2026-08-18 «оставь как есть») — now the FIRST ceiling to bind: at ~$1.5 an audit about five of the eight run per Saturday and the rest are counted `skipped` with `home_lane_budget_stop`. That is the intended shape, not a defect. |

Engineering defaults below that line are NOT owner-pinned: the fixer/verifier timeouts and
the per-work caps (retro $8 · mock-sync $3 · checkup $2).

## Split accounting
`run_budget_usd` ($70) meters the **repair loop only**. The Saturday works spend and the
home-skill lane's spend are recorded ON TOP and shown separately: `_Tally.cost_usd` is the
repair loop, `_Tally.works_cost_usd` the works, `_Tally.home_cost_usd` the home lane, and the
run row carries the sum in `cost_usd` with the shares in `meta.works_cost_usd` and
`meta.home_skill_cost_usd` (`conductor.py::_Tally`). A costly retro — or a passport sweep —
therefore never halves Saturday's repair capacity.

## The Saturday run, in order
`conductor.py::_run_workload`, then `_run_with_pool`'s close-out:

0. **Startup janitor** (`janitor.py::run_janitor`, before the run row is even opened, always
   under the run lock) — closes `running` rows whose pid is dead or NULL and older than
   10 minutes, removes leftover `selfheal-fixer-*`/`selfheal-trial-*` worktrees (a trial
   BRANCH is a deliverable and is kept), and unlinks work-order spills older than 24 h. Each
   step guarded on its own.
0b. **Front gates — only with the doors open** (`conductor.py::_front_gates`): the owner-claim
   probe, then the PREFLIGHT (`preflight.py::run_preflight`, one turn at $0.25 through the
   REAL fixer flag skeleton, one retry after 30 s). A dead or rate-limited environment, or a
   live owner claim, DEFERS the run — see below — before a cent of the works legs is spent.
1. **Estate refresh** — re-seed the artifact registry (`seed_estate.py`).
2. **Packages + memories** — passport rows for every plugin, the CLI itself and every memory
   file; marketplace drift becomes owner-review proposals. Auto-apply exists but requires
   open doors AND the official marketplace (`packages.py`).
3. **Rot checker** — TTL expiry + symbol drift, 14-day newborn grace, artifacts with
   unfinished repairs skipped (`checker.py`). It also queues any run finished >7 days ago
   with no `report_shown` metric (`checker.py::find_unreported_runs`).
3b. **Battery sweep** — every DISTINCT manifest battery against the INSTALLED hooks,
   deterministic and tokenless, so it runs even with the doors closed. A red on an untouched
   hook is silent corruption and becomes an `open` row (`batteries.py::sweep_all_batteries`).
4. **Living miner** — the trailing 8-day window of session records → metrics, usage counters
   and repeated-lookup signals; the machine's own sessions are filtered out (`miner.py`).
5. **Works (LLM, `--skip-works` disables)** — retro (Opus) → mock-sync (Sonnet) → checkup
   (Sonnet). Each is READ-ONLY and returns a JSON array; the conductor, which holds the DB
   rights, writes the rows (`launchers.py` + `works.py::run_works`). The RETRO's output is
   not a proposal list any more — it is `equip` / `cluster` / `reject` verbs applied to
   EXISTING rows (`works.py::ingest_retro`), so it can no longer feed its own input.
6. **Deterministic retro** — outcome stamps, veto-pattern demotion proposals, and the two
   expiry drains: a `proposal` with no hit for 90 days closes `obsolete`, a `waiting` row
   unclaimed for 90 days closes `rejected` (`retro.py::expire_stale_rows`).
7. **Doors + owner-claim gates** — stop here unless the doors are open and the owner is not
   working in the checkout.
8. **Decoys, then the repair loop** — under every limit above.
8b. **The home-skill lane** — the out-of-repo estate, after the repair loop and inside the
   same gates, metered by its own cap (`home_estate.py::run_home_skill_repairs`). Skipped
   without a single network call when its queue is empty.
9. **Close-out (after the run row is closed)** — breaker leg B, the trial
   close, then archive the transcripts of unfinished repairs, dump the DB, prune to the newest
   8 dumps. Each guarded on its own: a backup failure can never rewrite an honest run row.

### A deferred run, and its one retry
A failed front gate closes the run `deferred` with `planned=done=skipped=0`,
`meta.deferred_reason` (`owner_claim_live` / `preflight_dead` / `preflight_rate_limited`) and
the report flag UP — "Saturday spent nothing and here is why" is the news the owner needs.
A TIMER-triggered run then arms ONE transient timer,
`systemd-run --on-calendar="<stamp> Europe/Kyiv" --unit=selfheal-retry-r<run_id> systemctl
start selfheal-saturday.service`, for the next 03:00 Kyiv at least two hours ahead
(`interlocks.py::next_retry_at`; the zone MUST ride in the stamp — a naive one resolves to the
system zone). `state.retry_scheduled_at` caps it at one per 48 h, and any run that reaches the
repair loop clears that key. A MANUAL run never schedules anything: the operator is at the
keyboard and the CLI prints the reason.

## The home lane — the estate that lives outside the repo
**Its queue is EMPTY as of selfheal-f7b (2026-08-19): `~/.claude/skills` holds no skills any
more.** All 27 moved into this repo — 23 knowledge skills became parts of four groups under
`.claude/skills/`, three doing-tools became `.claude/commands/`, and `test-quality` split
between the two. The lane's CODE stays (`home_estate.py` · `repair_queue.py` ·
`worktrees.py` · `home_files.py` · `migrate_passports.py`) and still runs, skipping without a
network call on an empty queue; it becomes a DEAD candidate only once two Saturdays prove
that queue empty. Everything below describes how it works when it has rows.

Historically: the 27 global skills under `~/.claude/skills` were registered artifacts, but
`seed_estate.py` registers each under the ABSOLUTE path of its live directory. Nothing about
the git conveyor works for such a row: there is no branch to land, no diff to scope, nothing
to `git reset`. Before this lane they were fetched by the git queue anyway, handed a worktree
they could not use, and burned both attempts on `repair_fixer_made_no_commit`.

**Which rows — by TRUTH, not by address (selfheal-f7a).** The lane is no longer "is the path
absolute". `repair_queue.py::_HOME_SKILL_SQL` reads:

```
COALESCE(a.kind = 'skill' AND (a.path LIKE '/%'
                               OR (a.category = 'knowledge'
                                   AND r.repair_class = ANY($2::text[]))), FALSE)
```

with `$2 = sorted(PASSPORT_CLASSES)`. Still ONE predicate spliced into both queue reads
(`AND NOT …` for the git lane, `AND …` for the audit one), so the two can never drift and a
home row can never enter `_attempt_repair`. Guard:
`test_repair_queue.py::test_every_open_row_lands_in_exactly_one_lane` asserts the union of
the two lanes is every open row and the intersection is empty.

So a HOME skill rides this lane whole, and a REPO KNOWLEDGE skill rides it for its PASSPORT
rows only (`passport_missing`, `rot_ttl_expired`). Its CONTENT fixes stay in the git lane,
which can commit. The split is structural, not cosmetic: a passport audit completes with a DB
stamp the CONDUCTOR writes, and a git-lane fixer has no DB rights, so a passport row would be
un-completable there. `build_passport_audit_launch` therefore takes `repo_root` and anchors a
repo-relative artifact path to it — an absolute cwd for both worlds. Memory files are absolute
too but are `kind='memory'`, whose door is closed.

The old address-based Python twin (`is_home_skill`) is GONE — its last caller fell in this
phase: the CHECKER asks `wants_passport_audit`, and both queue reads ask `_HOME_SKILL_SQL`.

**Two branches**, by repair class (`home_estate.py::PASSPORT_CLASSES`):

| Branch | Classes | What it does |
|---|---|---|
| Passport audit | `passport_missing`, `rot_ttl_expired` | Read-only. Re-verifies the skill against the fact sheet, then either stamps its passport or files what is stale. |
| Content fix | anything else (`skill_content_stale`) | Writes, backed up and witnessed, judged by the same zero-context verifier the repo lane uses. |

**The audit's gate is MECHANICAL and belongs to the conductor.** A passport is stamped only
when the findings array is EMPTY — a `clean` verdict that lists a stale claim is treated as
stale (owner 2026-08-04: stamping a known-bad skill restarts its rot clock and silences the
checker for a whole TTL). A clean audit records `status='fixed'` with `verdict IS NULL` and
`verifier_model IS NULL`, deliberately: an audit CHANGES nothing, so no independent judge
weighed it. A stale one stamps nothing, opens ONE clustered `skill_content_stale` row and
closes itself `became_task` naming that row.

**The fact sheet** (`versions.py::build_fact_sheet`) is the audit's answer to "what is true
today", and it is EXTRACTED, never generated: 42 subjects read mechanically from PyPI, npm,
GitHub releases, endoflife.date and the Telegram changelog, built ONCE per run and handed to
every auditor verbatim with an explicit ban on overriding it from memory. A dead or
rate-limited source degrades to an explicit `unknown — could not read (…)` row; it never
raises and never silently disappears. No queue ⇒ the sheet is never built.

**Four fences on a home fixer**, because a skill lives outside every repo guard:
1. the launch cwd is an isolated worktree, so every repo hook still binds;
2. `--add-dir` leases the ONE declared skill dir — derived from the repair row, so no caller
   can lease a different one;
3. deny rules name the home settings and hooks by their `~/` paths as well as relatively;
4. the WITNESS: a sha256 manifest of every governed path under the home dir — skills,
   settings, hooks, the brain, memory notes (`home_files.py::_WITNESS_GLOBS`) — before and
   after (`home_files.py::home_estate_digest` + `changes_outside`). The CLI's own docs say
   deny rules "don't apply to arbitrary subprocesses that read or write files indirectly",
   so the outcome is proven, not trusted. The witness watches everything the deny rules
   name — a denied path it cannot see would make a bypassed deny undetectable.

A violation restores the skill, fails the attempt, logs `home_witness_violation` at ERROR and
queues an URGENT `home_lease_violation` row against `.claude/rules/selfheal.md` naming the
escaped paths. **The witness DETECTS an escape; it cannot UNDO one** — only the leased skill
is snapshotted, so the escaped write stays for a human to undo.

**Delivery and rollback are file backups** (`home_files.py::backup_skill` / `restore_skill`),
kept newest-2 per skill under `tooling/selfheal/backups/skills/<name>/` (gitignored). A failed
backup ABORTS before the fixer launches — an unbacked tree is never edited. A failed RESTORE
outranks the original failure: the attempt records `unrestored`, an urgent
`home_restore_failed` row escalates it, and the loop never retries the row (a retry would
snapshot the corruption as the new baseline). An unexpected exception mid-fix hits a crash
net that restores before the worktree is cleaned. Every failure path
restores; only a green verdict keeps the edit. An edit that changed nothing is a failed
attempt: this lane measures the EDIT, the way the repo lane measures the commit.

**Success is a DB stamp, not a commit** (owner-locked): a home repair records `status='fixed'`
with `commit_sha IS NULL`, which `AttemptResult.__post_init__` permits (its consistency guards
are one-directional).

**Caps.** `home_skill_repairs_per_run=8` (owner 2026-08-18) and `home_skill_budget_usd=$8`
(owner 2026-08-05, re-confirmed 2026-08-18), metering the home lane ALONE — see «Split
accounting». The MONEY binds before the count now: roughly five audits fit in $8, and the
remaining rows are honestly counted `skipped` with `home_lane_budget_stop`.

**Manual CLI** — `python -m tooling.selfheal.engine.home_estate`:
- `--list` — read-only: the rows the lane would take, the caps, the live door values. Spends
  nothing, changes nothing. (Use THIS to inspect wiring, never `conductor --run-type manual`,
  which with the doors open is a production run.)
- `--audit <skill dir>` — one owner-driven audit against the live DB; it queues the row it
  records against if none is open yet, so the outcome always lands in the same ledger.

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
`doc-miss` · `out-of-scope-idea`.

TWO LANES decide what the row becomes:

- **Unambiguous breakage** — add `--open` with `--action`, `--probe` and `--artifact`
  (argparse refuses a half-equipped one). The row lands `open`: launchable work, one hit is
  enough, and the DB CHECK is the real gate on whether it truly is launchable.
- **Friction** (the default) — the row lands `proposal`, keyed by (`artifact_id`,
  `repair_class`). Each new hit on that pair increments `meta.hits` ONLY when the calendar day
  differs from every day already recorded, inside a 60-day window
  (`journal_meta.py::merge_friction_hit`); `meta.evidence_log` keeps EVERY phrasing, so a row
  that conflated two real defects stays visible and splittable. The THIRD distinct day promotes
  an EQUIPPED row to `open`; a ripe-but-unequipped one is logged `friction_ripe_unequipped` and
  listed in the report. Day-distinctness is what stops one session triple-journaling itself to
  promotion, and it needs no session id — nothing carries one into Bash.

Do not conflate the two Ns: fresh friction promotes at 3, while a RECURRENCE of an
already-fixed defect is a new row and reopens at 1. Journaling the same thing twice is a no-op
(`journal.py::build_seed` hashes trigger+evidence into the seed key).

## Batteries — the hooks door's judge
A battery is a bash scenario script asserting a gate still BLOCKS what it must and PASSES what
it must. Eight live in `tooling/selfheal/batteries/`; `manifest.json` maps every wired hook to
the battery that judges it, how many scenarios it has, and whether a MACHINE repair of it
rides the shadow ladder (`shadow`, see below).

| Battery | Judges |
|---|---|
| `battery-b.sh` | `lib-config-sha.sh` (the owner-config manifest) |
| `battery-c.sh` | rules-gate · write-gate · watchman · harden-marker · dev/commit-ledger-gate · session-start · lib-git-classify |
| `battery-compaction.sh` | `pre_compact_snapshot.sh` · `session_start_compact_restore.sh` |
| `battery-checkout-claim.sh` | the claim guard + its session-start/end hooks + `lib-checkout-claim.sh` |
| `battery-git-guards.sh` | `block-git-push` · `block-dangerous-git` · `block-commit-on-reviewer-worktrees` |
| `battery-gates.sh` | `require-selfverify` · `require-selfcheck-stamp` · `require-agent-model-tag` |
| `battery-shadow.sh` | `lib-hook-shadow.sh` (the shadow dispatcher — see «Hook shadow ladder») |

Three rules make a battery a JUDGE rather than a witness:

1. **The judge is MASTER's.** `batteries.py::run_battery` runs the battery FILE from the main
   checkout with `HOOKS_DIR` pointed at the hooks under test, so a fixer editing batteries in
   its worktree changes nothing about judgment.
2. **Never act on one red.** `batteries.py::judge_hook_change` reruns:
   worktree green → `green` · worktree red + master red → `battery_infra_red` (the estate was
   already broken; the fix is NOT blamed, and the breakage becomes its own queued finding) ·
   master green + worktree retry green → `green` (flake filtered) · retry still red →
   `battery_red` (the fix is the culprit).
3. **"Couldn't run" is its own verdict.** A crash, a timeout or a missing file is
   `battery_error` — never a pass, never a culprit.

`manifest.json`'s `uncovered` list is EMPTY and shrink-only: a newly wired hook with no battery
turns `test_selfheal_guards.py::test_every_wired_hook_has_a_battery_or_is_allowlisted` red, and
`has_battery=false` shuts that hook's door mechanically.

A `kind='hook'` repair therefore carries two belts (`engine/hook_repair.py`):
`battery_admits` before the verifier (a non-green verdict fails the attempt WITHOUT merging, so
a pre-merge red is a discard with nothing to roll back), and `settle_landed_hook` after the
merge, which re-judges what actually landed against the INSTALLED hooks — red or error
`git revert`s it and records `meta.revert_reason`, green re-stamps
`.claude/approved-config.sha256` in the conductor's own commit.

Merge-time **diff-scope validation** applies to ALL repairs, not just hooks
(`worktrees.py::validate_diff_scope`): the branch's diff must be ⊆ {declared path, `tests/**`},
so whatever a fixer wrote outside its lease can never land — closing the write-gate's own
documented bash-redirect hole post-hoc.

## Hook shadow ladder
A hook that reads its own process context cannot be proven by its scenario battery: the
battery feeds fake stdin to a shell the real event never spawns, so the process context THE
HOOK reads is the very thing the battery fakes (`.claude/rules/process.md` §Hard boundaries —
LIVE-FIRE, repair 258). A HAND repair answers that with its own live-fire probe; when the
MACHINE repairs a hook (the Saturday engine, never a live session) this ladder supplies the
same proof mechanically, and it is the ONLY route the machine has. The FIXED
candidate is installed as a full bundle BESIDE the still-enforcing live hook; on every real
firing both run on the same live input and the same process topology; only the OLD one
decides; the exit codes are compared and one short JSONL event is logged.

HOUSE RULE: `lib-hook-shadow.sh` NEVER rides its own ladder — its manifest row carries
`shadow: false`, and `shadow_bundle.py::validate_bundle` refuses any bundle that carries the
dispatcher (the enforce swap would install it over the live one). A mechanism must not verify
its own repair, so this lib is repaired the way the gate scripts that check the OTHER doors
are: its battery, plus a live-fire probe run by hand.

| Surface | File · symbol |
|---|---|
| The dispatch itself (fast path, live path, verdicts, replay, warn-stage visibility) | `.claude/hooks/lib-hook-shadow.sh::hook_shadow_dispatch` |
| The stanza the 12 decision hooks carry | each hook's `# hook-shadow dispatch` block; drift-lock `tests/test_selfheal_guards.py::test_every_shadow_hook_carries_the_dispatch_stanza` |
| Which hooks may ride | `manifest.json`'s `shadow` flag → `engine/shadow.py::shadow_lane_for` |
| The bundle's shape and admissibility | `engine/shadow_bundle.py::validate_bundle` |
| The rung arithmetic | `engine/shadow_bundle.py::evaluate_rung` |
| The install-time judge, and the row's `cmd:` probe | `engine/shadow.py::admit_candidate` · `engine/shadow.py::_main` (`--admit` / `--list`) |
| Saturday step 3c — ingest, metrics, rotation | `engine/shadow.py::ingest_shadow_events` |
| Saturday step 8a — kill, promote, enforce, expire, prune | `engine/shadow.py::settle_shadow_ladders` |
| The conductor-owned install stamps | `engine/hook_repair.py::stamp_shadow_install` |
| The live-hook landing refusal | `engine/hook_repair.py::refuse_live_hook_edit` |
| The two prompt contracts | `engine/launchers.py::_SHADOW_BLOCK_FIXER` / `_SHADOW_BLOCK_VERIFIER` |
| The lane's lease | `engine/repair_queue.py::shadow_lease_roots` |

### The bundle and the runtime records
`.claude/hooks/shadows/<hook>/` holds the FULL candidate — the hook file plus every lib it
sources, unmodified libs copied verbatim — and `shadow.json`. The fixer writes `stage`,
`repair_id` and `expected_divergences`; `old_sha`, `installed_at` and `stage_since` are
CONDUCTOR stamps (`hook_repair.py::stamp_shadow_install`). The bundle's `.sh` files ride
`lib-config-sha.sh`'s recursive glob, so install, enforce and removal each carry a re-stamp;
`shadow.json` does not, so a stage flip needs none. `seed_estate.py::_hook_seeds` skips
`shadows/**`: a candidate is its repair row's artifact, never an estate row.

Runtime records live in the COMMON git dir — one home for the main checkout and every linked
worktree, so a kill flag is honoured park-wide: `.git/hook-shadow/events.jsonl` (ts, hook,
stage, both exit codes, verdict, tag, cand_ms, input SHA prefix, tool, session id — NEVER the
raw input), `.git/hook-shadow/<hook>.disabled` (the kill flag) and
`.git/hook-shadow/disagree-<ts>-<hook>.json` (the quarantined input and both outputs, read as
a foreign file, never spliced into a prompt, pruned at the age cap).

### The five verdicts
Given the old hook exited `o` and the candidate `c` (`lib-hook-shadow.sh::_hook_shadow_verdict`):

| Verdict | When | What follows |
|---|---|---|
| `agree` | `o == c` | the guardrail surface; counted |
| `intended` | `o != c`, the candidate printed `HOOK_SHADOW_INTENDED: <tag>` on stderr, and `<tag>` is in `shadow.json.expected_divergences` | counted, reported, never a kill |
| `disagree` | `o != c` with no tag or an UNDECLARED one | the flag is written ON THE SPOT, the input is quarantined, and Saturday removes the bundle and parks the row |
| `cand_timeout` | the candidate exceeded `timeout 2` | budgeted, never a kill (noise, not semantics) |
| `cand_error` | the candidate exited anything outside {0, 2} | budgeted, never a kill |

The allowlist is HARNESS-held: the candidate emits the tag because only it knows the state,
but it can only spend a DECLARED one. Three belts keep the declaration honest — every declared
tag must appear in the candidate's text AND in the hook's battery file, duplicates are refused
(`shadow_bundle.py::_tag_problems`), and the intended share is capped per rung.

### The stages, and what promotes
`shadow` (always silent) → `warn` (a non-agreement is surfaced to the session ONCE: as a
`{"systemMessage": …}` line when the old hook printed nothing to stdout — then it is the only
thing on stdout — and on the hook's stderr otherwise, so the replayed stdout stays pure) → the
ENFORCE SWAP, which is not an on-disk stage
but the engine's act, in order: refuse when `sha256(live hook) != old_sha` and park
`superseded`; else copy the candidate over the live hook, delete the bundle and re-run the
battery against the INSTALLED set. If that battery is RED the swap is undone — the old bytes
are restored, the config manifest is re-stamped and the row parks `battery_red`. A swap whose
COMMIT git refuses is undone the same way — old bytes back, the bundle restored from git, the
rung left open to retry next Saturday — because a `fixed` row must carry its commit (the
evidence law). Only if the battery is GREEN and the commit landed does the engine re-stamp the
config manifest and stamp the row `fixed` with `green_tier='fact'`.

A rung's WINDOW is the firings since that rung began — since `stage_since`, the last stage
transition. It promotes only when ALL of these hold of that window
(`shadow_bundle.py::evaluate_rung`, limits in `engine/limits.py`): ≥
`shadow_min_days_per_rung` (7) days · ≥ `shadow_min_firings_per_rung` (50) firings · 0
disagreements · ≤ `shadow_error_budget` (3) candidate errors · declared-divergence share ≤
`shadow_intended_share_max` (0.20). PARK-WIDE, across every hook, at most `shadow_max_live` (4)
candidates ride at once (`repair_queue.py::_skip_reason` skips the fifth as `shadow_cap`); a
candidate whose window never fills is removed and parked `insufficient_traffic` once it is
older than `shadow_max_age_weeks` (8).

### Invariants
- **The shadow can never block or break a session.** Any problem BEFORE stdin is read returns
  to the hook's own body with stdin untouched; once stdin HAS been read the old hook's result
  is authoritative, whatever the candidate does; a logging failure is swallowed. The one
  fail-closed case is the law every gated hook already follows for its own tool failures: if
  the old hook cannot be re-executed after stdin was consumed, exit 2 rather than let an
  ungated write through.
- **The lib never arms its caller.** Shell options are set inside `hook_shadow_dispatch` and
  restored before every return — a sourced top-level `set -u` kills the hook that sourced it
  with exit 1, i.e. the gate silently stops gating (battery-shadow scenario 14).
- **Synthetic traffic never reaches the real-traffic log.** `batteries.py::_base_env` exports
  `HOOK_SHADOW_SKIP=1`, and each of the seven battery scripts exports it itself, because a
  hand run never passes through the runner. `battery-shadow.sh` is the one exception: the
  variable is what it tests.
- **The live hook is never edited by a shadow-lane fixer** — `hook_repair.py::refuse_live_hook_edit`
  refuses that diff before anything merges, and an unreadable `git diff` refuses too.
- **A landed candidate is `shadowing`, not `fixed`** (migration `008_hook_shadow.sql`): the
  attempt succeeded, the repair has not. The checker's lease, the archive's transcript keep,
  `mark_report_shown` and `has_live_sweep_finding` all count it as unfinished work. A landed
  bundle whose `shadow.json` cannot be stamped parks the row `waiting` (`stamp_failed`)
  instead — an unstamped `shadowing` row would ride no clock and reach no report.
- **The log never rotates while a ladder is live** (`shadow.py::_rotate`): the settle leg
  re-tallies each rung's WHOLE window from `events.jsonl` in the same run, minutes after
  ingest — growth stays bounded by the bundles' own lifecycle and the age cap.

`battery-shadow.sh` (18 scenarios) is the lib's own judge: the fast path, the fail-open law
under `set -e`, replay byte-fidelity, each verdict, the kill and its quarantine, the
slash-less `$0`, the no-recursion count, the no-raw-input event, the jq-absent degrade, the
option-leak pin and the warn-stage visibility in both its output shapes.

## Trial mode (D27.2)
While `state.trial_runs_left > 0` the conductor opens ONE worktree per run on
`selfheal/trial-run-<id>`, branched from CURRENT master, and lands every green repair THERE —
master is untouched, so the owner reviews `git diff master..selfheal/trial-run-<id>` before the
machine is ever allowed to write to the branch he works on. From CURRENT master every run,
never a reused branch: a week-old one conflicts and reports "trial complete" over an empty diff.
At close-out the WORKTREE is removed and the BRANCH is KEPT — the report names it. The counter
is spent only when the run actually attempted something, so an empty Saturday cannot burn a
review run. The owner's "ok" (`set_state('trial_runs_left', '0', …)`) resumes straight-to-master
landing. Code: `engine/trial.py` + `worktrees.py::create_trial_worktree`/`remove_trial_worktree`.

## For the owner
**You should not need any of this.** After a run that did anything, your NEXT session opens
with two lines from `session-start.sh`:

```
selfheal: doors=open open=39 unreported-fixed=22
selfheal: run 12 report pending — done 3 failed 1 reverted 1 skipped 4
```

The second line means that session owes you the report IN CHAT before its own work — what was
repaired, what failed, what was reverted and why, what is parked, and (during the trial) which
branch to review. The report covers EVERY unreported row, not just the newest run's: rows are
grouped by run, newest first, then an «earlier fixes (no run recorded)» group, and each is
rendered in full — one line per row, never collapsed into a counter (your ruling of
2026-08-11). `store.py::mark_report_shown` stamps exactly that set in one transaction. It nags at every session start until someone renders it, and a run left
unreported for 7 days becomes a repair the machine queues against itself. Vetoing is still just
`git revert`.

The commands below are for when you want to look yourself. Everything is `psql -d selfheal`.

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
  `claude_proc.py` · `repair_queue.py` · `interlocks.py` · `worktrees.py` ·
  `works.py` (the Saturday LLM legs + the retro verbs) · `batteries.py` (the manifest, the
  runner, the judge, the sweep) · `hook_repair.py` (the two hook belts) · `trial.py` ·
  `home_estate.py` (the out-of-repo lane: audit + content fix + its CLI) ·
  `preflight.py` (the launch-path smoke probe) · `janitor.py` (the startup reaper) ·
  `scheduler.py` (the ready queue) · `env_deaths.py` (what both lanes do after one) ·
  `shadow.py` (the hook shadow ladder: the judge, the Saturday leg, the `--admit` CLI) ·
  `shadow_bundle.py` (its pure half: the bundle, the events, the rung evaluator)
- Modules: `tooling/selfheal/` — `store.py` · `model.py` · `sanitize.py` · `checker.py` ·
  `packages.py` · `miner.py` · `retro.py` · `archive.py` · `journal.py` ·
  `journal_meta.py` (the pure friction counter) · `migrate_observations.py` ·
  `seed_estate.py` · `seed_repairs.py` · `backfill_metrics.py` ·
  `versions.py` (the current-versions fact sheet) · `home_files.py` (backups + the witness) ·
  `seed_passport_findings.py` (the f6 parked-findings backfill) ·
  `migrate_passports.py` (f7b's passport carry: mapping-as-input, dry-run by default)
- Skills tooling: `tooling/skills/trigger_bank/` — `banks/` (four harvested banks, 80
  written questions) · `retired.json` (the ONE source of retired names, read by the
  description-union guard) · `runner.py` (the isolated harness + the scorer) ·
  `baseline/` (the pre-move per-model numbers)
- Schema: `tooling/selfheal/db/migrations/` — `001_init.sql` · `002_f5a_expand.sql` ·
  `003_f5a_contract.sql` · `004_f5a_null_holes.sql` · `005_decoy_status.sql` ·
  `006_tool_kind.sql` · `007_engine_hardening.sql` · `008_hook_shadow.sql` ·
  `009_artifact_parts.sql`
- Batteries: `tooling/selfheal/batteries/` — `manifest.json` + eight `battery-*.sh`
- Estate side: `.claude/hooks/lib-hook-shadow.sh` + the candidate bundles under
  `.claude/hooks/shadows/<hook>/`; runtime traces in the common `.git/hook-shadow/`
- Trigger: `tooling/selfheal/systemd/selfheal-saturday.{timer,service}`
- Guards: `tests/test_selfheal_guards.py` · `tests/tooling/selfheal/` ·
  `tests/tooling/skills/` · `tests/test_skill_size_drift.py` (size + anchored links) ·
  `tests/test_skill_descriptions.py` (the description-union guard)
- Cross-links: `.claude/rules/selfheal.md` (the ruler + the doors table) ·
  `.claude/skills/harden-skill/` (the repair spine) · `.claude/rules/agent-models.md`
  (the D26 model ladder)
