# System — selfheal (the estate repair machine)
Technical twin of the selfheal machine: the DB it reasons over, the Saturday run, the doors that gate it. Source of truth: `tooling/selfheal/` code + `tooling/selfheal/db/migrations/`.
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
Database `selfheal` (separate from the bot's). Schema: `tooling/selfheal/db/migrations/` —
`001_init.sql`, then `002_f5a_expand.sql` (lifecycle columns + the `closed` status),
`003_f5a_contract.sql` (the three CHECK laws below) and `004_f5a_null_holes.sql` (re-binds
the open/closed laws with explicit NOT NULL arms — a bare CHECK passes on NULL).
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
proof) · `source_session` · `probe` (registered at trip time) · `action` (the PRESCRIPTION —
what to do about it, written when the row is QUEUED and never overwritten) · `result_summary`
(the fixer's after-the-fact summary; it used to overwrite `action` and destroy the
prescription) · `commit_sha`/`edits` · `attempts` · `verifier_model`/`verdict`/`green_tier`
(`fact`/`model_opinion`) · `provisional_until_uses` · `status` (`open` · `fixed` · `reverted` ·
`waiting` · `proposal` · `closed`) · `close_label` (`became_task`/`rejected`/`obsolete`) +
`close_reason` (free text, MANDATORY) · `outcome` (`holding`/`recurred`) ·
`tokens`/`cost_usd`/`run_id` · `meta`. **`meta.seed_key` is uniquely indexed**
(`idx_repairs_seed_key`) — that is what makes every seeding, migration and detection
rerunnable without duplicates.

Three CHECK laws bind EVERY writer, `psql` sessions included (`003_f5a_contract.sql`,
NULL arms re-bound in `004_f5a_null_holes.sql`):

| Constraint | Law |
|---|---|
| `chk_repairs_status` | the six statuses above. `owner_reviewed` is GONE: it was terminal, no queue read it and no code left it, so a consumed finding was indistinguishable from an accepted-but-never-built one (65 rows died there). |
| `chk_open_launchable` | `open` ⇒ non-empty `action` AND an `artifact_id` AND a probe starting `cmd: ` or `text: `. The DB cannot hold a row a run would fetch and put back. |
| `chk_closed_reasoned` | `closed` ⇒ a known `close_label` AND a non-empty `close_reason`. A label alone repeats the graveyard in miniature — these rows have no browsing UI, so the row IS the record. |

`meta` keys the machine writes: `hits` + `hit_days` + `evidence_log` (the friction counter) ·
`reported_at` (the chat report stamped it) · `battery_verdict` · `revert_reason` ·
`clustered_from` · `decoy`.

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
back to the queue. A `kind='hook'` repair carries two extra belts (below), and while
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
it must. Seven live in `tooling/selfheal/batteries/`; `manifest.json` maps every wired hook to
the battery that judges it and how many scenarios it has.

| Battery | Judges |
|---|---|
| `battery-b.sh` | `lib-config-sha.sh` (the owner-config manifest) |
| `battery-c.sh` | rules-gate · write-gate · watchman · harden-marker · dev/commit-ledger-gate · session-start · lib-git-classify |
| `battery-compaction.sh` | `pre_compact_snapshot.sh` · `session_start_compact_restore.sh` |
| `battery-checkout-claim.sh` | the claim guard + its session-start/end hooks + `lib-checkout-claim.sh` |
| `battery-git-guards.sh` | `block-git-push` · `block-dangerous-git` · `block-commit-on-reviewer-worktrees` |
| `battery-gates.sh` | `require-selfverify` · `require-selfcheck-stamp` · `require-agent-model-tag` |
| `battery-info.sh` | `skill-eval.sh` (smoke: it decides nothing, so its failure mode is silent death) |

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
selfheal: doors=closed open=39 unreported-fixed=22
selfheal: run 12 report pending — done 3 failed 1 reverted 1 skipped 4
```

The second line means that session owes you the report IN CHAT before its own work — what was
repaired, what failed, what was reverted and why, what is parked, and (during the trial) which
branch to review. It nags at every session start until someone renders it, and a run left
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
  `claude_proc.py` · `repair_queue.py` · `decoys.py` · `interlocks.py` · `worktrees.py` ·
  `works.py` (the Saturday LLM legs + the retro verbs) · `batteries.py` (the manifest, the
  runner, the judge, the sweep) · `hook_repair.py` (the two hook belts) · `trial.py`
- Modules: `tooling/selfheal/` — `store.py` · `model.py` · `sanitize.py` · `checker.py` ·
  `packages.py` · `miner.py` · `retro.py` · `archive.py` · `journal.py` ·
  `journal_meta.py` (the pure friction counter) · `migrate_observations.py` ·
  `seed_estate.py` · `seed_repairs.py` · `backfill_metrics.py`
- Schema: `tooling/selfheal/db/migrations/` — `001_init.sql` · `002_f5a_expand.sql` ·
  `003_f5a_contract.sql` · `004_f5a_null_holes.sql`
- Batteries: `tooling/selfheal/batteries/` — `manifest.json` + seven `battery-*.sh`
- Trigger: `tooling/selfheal/systemd/selfheal-saturday.{timer,service}`
- Guards: `tests/test_selfheal_guards.py` · `tests/tooling/selfheal/`
- Cross-links: `.claude/rules/selfheal.md` (the ruler + the doors table) ·
  `.claude/skills/harden-skill/` (the repair spine) · `.claude/rules/agent-models.md`
  (the D26 model ladder)
