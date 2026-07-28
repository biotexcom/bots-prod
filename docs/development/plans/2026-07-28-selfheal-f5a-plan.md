# selfheal-ф5а — implementation plan (Execute-ready, zero-context)

**Design (the spec — read it FIRST, whole):** `docs/development/plans/2026-07-28-selfheal-f5a-design.md`
**Hand-off:** `docs/development/handoff/selfheal-f5a.md`
**Stage:** Plan · written 2026-07-28 · Execute may run in TWO sessions (split at Task 9).

---

## 1. Context briefing

### 1.1 What this phase is
The selfheal machine (`tooling/selfheal/`) is fully built and has run by timer once — run 3,
2026-07-25 — and repaired nothing. This phase makes it repair without the owner in the loop:
the DB refuses to hold an unlaunchable queue row, the `owner_reviewed` graveyard becomes a
reasoned `closed`, friction observations promote themselves on 3 distinct-day hits, the HOOKS
door opens behind a battery gate, the D27.2 trial lands, and the run report reaches the owner
in chat through a nagging flag. Design §3 lists the ten changes; this plan implements them as
20 tasks.

### 1.2 Architecture + stack (what the executor is walking into)
- **Language/stack:** Python 3.13, asyncpg (raw SQL, no ORM), structlog, dataclasses +
  StrEnum, `uv run` for everything. Bash for hooks and batteries. Postgres **18.4**
  (verified: `psql -d selfheal -tAc "select version()"` → `PostgreSQL 18.4 (Ubuntu …)`).
- **The machine's own DB** is `selfheal`, SEPARATE from the bot's (`db/migrate.py` never learns
  about it). Its runner is `tooling/selfheal/db/migrate.py::run_selfheal_migrations`, single
  namespace, filename order, advisory lock `77_000_002`, each file inside its own transaction.
- **One writer:** `tooling/selfheal/store.py::SelfhealStore` is the ONLY module that INSERTs /
  UPDATEs; every text value passes `sanitize_for_db` there (D29-C2). Reads may query the pool
  directly. **Every new write in this phase goes through the store — no exceptions.**
- **The conductor** (`tooling/selfheal/engine/conductor.py`) is the runtime: limits, run lock,
  leases, merge-one-at-a-time, the honest remainder, the breaker. Models only propose diffs and
  verdicts.
- **Time is UTC end-to-end** (D25). `datetime.now(UTC)` is correct here and the naive-clock
  guard does not scope `tooling/` (`tests/test_rule_guards_drift.py:36` walks `apps` + `libs`
  only — verified). Tests inject a `today`/`now` parameter rather than patching a clock.

### 1.3 Read FIRST (in this order, in full)
1. `docs/development/plans/2026-07-28-selfheal-f5a-design.md` — the spec. §3 is the change map,
   §4 the mechanics, §5 the pre-mortem with mitigations.
2. `docs/development/handoff/selfheal-f5a.md` — LOCKED decisions + gotchas.
3. `docs/development/selfheal-f5a-input.md` — owner verbatims + the §3c triage that is INPUT to
   Task 5 (the pass RE-VERIFIES it; it is not gospel — see design §4.3).
4. `.claude/rules/selfheal.md` (the ruler + doors table) · `.claude/rules/process.md` (Hard
   boundaries) · `.claude/rules/database.md` (§15–20 migrations) · `.claude/rules/testing.md`
   (§1 run command) · `.claude/rules/error-handling.md` · `.claude/rules/logging.md`.
5. The code seams: `tooling/selfheal/{store,model,journal,checker,retro,seed_estate,seed_repairs}.py`
   + `tooling/selfheal/engine/{conductor,repair_queue,launchers,worktrees,interlocks,decoys,limits}.py`
   + `tooling/selfheal/db/migrations/001_init.sql` + `tooling/selfheal/batteries/*.sh`.

### 1.4 Global constraints (exact values — all verified this session)
| Constraint | Value | Where it bites | Proof |
|---|---|---|---|
| File-length cap | **1000 lines**, allowlist is SHRINK-ONLY | `conductor.py` is **987** lines today — Task 1 exists solely to buy headroom | `uv run python -c "from tooling.dry.size_ratchet import MAX_FILE_LINES,load_baseline,overlong_files; …"` → `MAX_FILE_LINES = 1000`, allowlist `{apps/potential/mcp_producer_tools.py, apps/doctor/services/board_service.py, apps/lab/services/lab_intake_service.py}` |
| Rule-file cap | **100 lines** | `.claude/rules/selfheal.md` is **87** today; Task 20 must land §Report + doors edits INSIDE 100 | `tests/test_skill_size_drift.py:23` `_RULE_CAP_LINES = 100` |
| Skill/command cap | **250 lines** | `.claude/commands/process-retro.md` is 65 → Task 19 rewrite has room | `tests/test_skill_size_drift.py:20` |
| `# noqa` ratchet | C901 36 · PLR0912 8 · PLR0913 59 · PLR0915 24 — **shrink-only** | no new suppression anywhere in this phase; an over-cap signature is fixed by extraction | `tooling/dry/size-baseline.json` via `load_baseline` |
| Owner-config sha lock | sha256 over `settings.json` + `settings.local.json` + **every** `.claude/hooks/**/*.sh` | ANY hook edit (ours in Task 18, the machine's in Task 15) turns `tests/test_selfheal_guards.py::test_settings_and_hooks_match_owner_approved_sha` RED until re-stamped | `.claude/hooks/lib-config-sha.sh:6` + `tests/test_selfheal_guards.py:57-85` |
| Frozen limits | `repairs_per_run=12` · `attempts_per_repair=2` · `run_budget_usd=10.0` · `run_wall_clock_s=10800` · `concurrent_fixers=4/6` · `max_turns_per_session=150` | **do not touch** — owner-frozen (D22), pinned by `tests/tooling/selfheal/engine/test_limits.py` | `tooling/selfheal/engine/limits.py:20-27` |
| Line length | ≤88 cols (ruff) | every snippet copied out of this plan already satisfies it | project ruff config |
| Test command | `pytest tests/` — the ONE canonical command for any green claim | `.claude/rules/testing.md` §1 |

### 1.5 Skill audit trail (dev-plan §2 — MANDATORY)
| Skill | Read / skip | Why — and what it decided in THIS plan |
|---|---|---|
| `python-idioms` | **READ in full** (342 lines) | §1 truthiness (`if x is not None` where 0/"" are valid — the friction `hits` counter), §2 guard clauses in `judge_hook_change`, §7 no mutable defaults (`meta` merges return NEW dicts), §8 `removeprefix` (already the probe parser's shape), §11 no `type(x) ==`, no bare `except` |
| `error-handling-patterns` | **READ in full** (217 lines) | §2 `raise … from e` on the migration DO-block failure path, §3 log-OR-raise (the store raises, the conductor logs), §4 minimal try scope (only the `subprocess.run` is inside the try in `run_battery`), §6 retry — confirms **no stamina here**: every call is local Postgres or a local subprocess, neither an external API |
| `structured-logging` | **READ in full** (262 lines) | §Event naming snake_case verb phrases (the 17 names in §2), §What to log — boundaries not tight loops (the sweep logs ONE `battery_sweep_completed` with counts, never per-scenario), §Exception logging `logger.exception` for unexpected, `warning(exc_info=True)` for expected-but-traced; `structlog.testing.capture_logs` is the assertion tool where a task pins an event |
| `python-testing-strategies` | **READ in full** (357 lines) | this project is `asyncio_mode = "auto"` → **no `@pytest.mark.asyncio` markers** in any snippet below; `@pytest_asyncio.fixture` for async fixtures; the ⚠️ "delete-all is only safe on a DB this worker owns" rule is already satisfied — `selfheal_pool` creates a per-xdist-worker DATABASE; AAA + one concept per test |
| `postgres-patterns` | **READ in full** (195 lines) | §1 never interpolate SQL — the ONE dynamic identifier (the discovered constraint name) uses `format('%I', …)`, PG's own identifier quoting, which is the whitelist-equivalent for a catalog-read name; §13 catch specific asyncpg exceptions (`CheckViolationError`); §14 transactions via `async with pool.acquire() … conn.transaction()` for `mark_report_shown`; §18/§19 row locks — `FOR UPDATE` for the friction counter |
| `python-design-patterns` | **READ** (first 150 lines — patterns 1–3 + the typing block; the remaining GoF catalogue is not exercised here) | "start with functions, graduate to Protocol classes only for state + multiple methods" → the three new modules are plain functions + frozen dataclasses, NO classes; `type` aliases and `Literal` over stringly-typed status |
| `python-layered-architecture` | **READ** (first 110 lines — selection + layered contracts; the Clean/Hexagonal/DDD halves do not apply to a CLI tool) | the decision tree lands on **Layered (default)** for a script-shaped tool; the iron rule "dependencies point DOWN only" is why `works.py` imports `ConductorConfig` under `TYPE_CHECKING` instead of the conductor importing upward |
| `test-quality` | **READ in full** (224 lines) | property tests (hypothesis) for the friction merge and the diff-scope validator — invariant + boundary properties; its own "when NOT" excludes the thin store CRUD; mutation testing targets services, so it stays out of this phase (design §7 also parks it) |
| `dry` (`SKILL.md` in full + all seven `cards-*.md` shards + `docs/system/dry-registry.md`) | **READ** | catalog check — see §1.6; §3 glossary drove every new symbol name in §2 |
| `harden-skill` (`SKILL.md:38-46`, `hooks.md:76-86`, `gates.md:36-46` — the three door-prose sites; `spec-template.md` at Execute) | **READ (targeted)** | Task 20 edits those exact lines; `spec-template.md` is Read IN FULL by the executor at T20 (it drives the knowledge-sync) |
| `async-python-patterns` | **READ** (first 130 lines — TaskGroup, as_completed, timeouts, cancellation) | `asyncio.timeout()` over `wait_for()`; the battery subprocess runs through `asyncio.to_thread` (the existing `_rerun_probe` shape), never blocking the loop inside the fixer `TaskGroup` |
| `context7` | **USED** | PostgreSQL 18 `ALTER TABLE … NOT VALID` / `VALIDATE CONSTRAINT` semantics (§3 ledger) |
| `telegram-features` · `fastapi-patterns` · `redis-patterns` · `webapp-*` · `ios-telegram-style` · `js-performance` · `mobile-form-ux` · `vanilla-js-modern` · `webapp-architecture` · `webapp-styles` · `telegram-webapp` · `mock-telegram-server` | **SKIP** | proof: this phase touches ZERO bot code — `git diff --stat` at the end must show only `tooling/selfheal/**`, `tests/**`, `.claude/**`, `docs/**`. No aiogram, no FastAPI route, no Redis key, no frontend file appears in any task. |
| `docker-patterns` · `docker-networking-images` | **SKIP** | proof: no Dockerfile / compose file is touched; the only container involved is the already-running dev test-PG (`deployment/dev/compose.test.yaml`), which this phase does not modify |
| `python-performance` | **SKIP** | proof: the hot loop is 12 repairs/week over a ~160-row table; no path in this phase is perf-sensitive (design §Frozen limits) |
| `tighten-types` · `try-except` | **SKIP at Plan** | they are EXECUTE-time audit skills — `dev-execute` runs them on the code written |
| `pre-mortem` | **SKIP** | the design already carries its grill catalogue (§5, G1–G10) |

### 1.6 Catalog check (REUSE-CATALOG gate)
**Catalog checked:** cards read — `cards-doctor.md`, `cards-lab.md`, `cards-libs.md`,
`cards-libs-flows.md`, `cards-libs-llm.md`, `cards-libs-telegram.md`, `cards-potential.md`
(all seven shards beside `.claude/skills/dry/SKILL.md`); `docs/system/dry-registry.md` read;
`docs/system/dry-symbols/` holds shards for `ad_telegram · call_bot · doctor · lab · libs ·
potential · qa` only — **there is no `tooling/` shard**, and `grep -ln selfheal
.claude/skills/dry/cards-*.md` returns nothing (verified this session). The estate-lifecycle
domain has no catalog neighbour, exactly as the design's probe found
(`others/research/reuse-probe-f5a-2026-07-28.txt`, design §New components/concepts).
**Nearest components considered and NOT reused:** `libs/core/i18n` + `libs/models/enums.py`
(bot-domain enums — wrong domain), `apps/doctor/services/board_service.py` idempotent-posting
resume (same *shape* as the trial landing, but it is Telegram-surface state, not git refs).
**Reused instead (the machine's own mechanisms, per the design's verdict):**
`tooling/selfheal/store.py` (the sanitize choke point gains close/equip/report methods) ·
`tooling/selfheal/journal.py` (lanes on the existing CLI) · `tooling/selfheal/checker.py`
(action templates beside the existing probe templates; new findings ride `insert_repair_seed`) ·
`tooling/selfheal/retro.py` (expiry beside the existing stamps) ·
`tooling/selfheal/engine/worktrees.py::_git` + `cherry_pick_into_master` (generalized, not
re-written) · the `HOOKS_DIR` pattern of `tooling/selfheal/batteries/battery-c.sh` ·
`.claude/hooks/lib-config-sha.sh` (re-stamp, not a second sha implementation) ·
`tests/test_selfheal_guards.py` (the drift-lock home — hand-off gotcha: extend this file,
never a second mechanism).
**No re-run of the reuse probe was needed:** Plan introduces no component the design's probe
concept list did not cover (`engine/works.py` is a pure MOVE of existing code; the config
re-stamp REUSES `lib-config-sha.sh`).

### 1.7 Out of scope (design §7 — do not drift into these)
Prod brains (`ai/**`) door · autonomous deletion under `others/` (report-only) · any delivery
outside the box (Telegram/mail) · `settings.json` and NEW hook wiring (owner's button forever) ·
resolving the ~23 owner-class findings themselves · the retro's LLM half beyond the contract
rewrite · ф6–ф9 · miner/packages/decoy-holdback content · owner-frozen limit numbers · battery
mutation-testing.

---

## 2. Norms & Safeguards

**Naming** (dry §3 glossary — `build_*`/`render_*` for surfaces, `<x>_for_<y>` for maps,
`ensure_*`/`validate_*` for guards):
`door_key_for(kind, world)` · `battery_for_hook(path)` · `run_battery(...)` ·
`validate_diff_scope(...)` · `branch_for_trial(run_id)` (mirrors the existing
`branch_for_fixer`) · `merge_friction_hit(...)` · `close_repair` / `equip_repair` /
`mark_report_shown` (verb + object, matching `stamp_outcome` / `record_attempt_result`).

**Typing** — `mypy --strict` clean first time. Every closed set is a `StrEnum` (persisted) or a
`Literal` (in-process mirror of a CHECK); constant collections are `frozenset`; new data shapes
are `@dataclass(frozen=True, slots=True)`; absence is `| None`, never a sentinel string. A bare
`str` for a closed set is a DEFECT.

**Tests** — `asyncio_mode = "auto"` (`pyproject.toml:115`), so async tests carry **no**
`@pytest.mark.asyncio` marker and async fixtures use `@pytest_asyncio.fixture`. `addopts` already
holds `-n auto --dist worksteal --import-mode=importlib`; `selfheal_pool` gives each xdist worker
its own DATABASE, so nothing needs an `xdist_group`. Where a task pins a log event, assert it
with `structlog.testing.capture_logs`, not by scraping stdout.

**Errors** — narrow catches only. Subprocess: `subprocess.TimeoutExpired` and `OSError`
explicitly, never bare `except Exception` (the two existing deliberate catch-alls in
`conductor.py:256` and `_close_out` stay as they are — they are documented batch-boundary
invariants). Fail-closed is the house law: "couldn't check" never reads as pass
(`battery_error` ≠ `battery_red`). No retry decorators anywhere in this phase: every call is
local Postgres (asyncpg Pool reconnects) or a local subprocess, both explicitly exempt in
`.claude/rules/error-handling.md` §4.

**Logging** — every new leg emits a PAIRED `*_started` / `*_completed` event (the park-wide
pairing guard `tests/test_rule_guards_drift.py::test_flow_log_events_are_paired_started_completed`
is shrink-only-allowlisted and will go red on an unpaired name). New event names, all carrying
`run_id` and — where applicable — `repair_id`:
`battery_started` / `battery_completed` · `battery_infra_red` · `battery_sweep_started` /
`battery_sweep_completed` · `trial_landing_started` / `trial_landing_completed` ·
`diff_scope_rejected` · `repair_reverted_post_merge` · `config_manifest_restamped` ·
`friction_hit_recorded` · `friction_promoted` · `repair_closed` · `repair_equipped` ·
`report_pending_flagged` · `report_shown` · `resort_pass_started` / `resort_pass_completed`.
Skips are logged PER REASON, never lumped: `repair_skipped_no_artifact` ·
`repair_skipped_unparseable_probe` (existing) · `repair_skipped_door_closed` ·
`repair_skipped_no_battery`.

**Error surfacing** — the conductor runs OUTSIDE the bot process (systemd timer), so there is
no `TelegramErrorHandler` to attach and nothing user-facing to degrade: the surfacing contract
here is (a) `logger.exception` / `logger.warning` into the systemd journal on every failure
path, AND (b) a DB row that the owner's chat report renders — a failure that produces neither
is a defect. Nothing in this phase is reachable from a bot request path.

**Security** — no SQL string interpolation: every value is a `$n` parameter. The ONE dynamic
identifier in this phase is the discovered constraint name in migration 002, interpolated with
`format('… %I', con)` (Postgres identifier quoting), never `%s`. All third-party text
(retro/fixer output, journal evidence, actions) passes `sanitize_for_db` at the store.
Retro-authored `action` text is provenance-tainted and stays bounded at execution by lease +
deny rules + diff-scope + verifier + battery (design G9).

**Migrations** — expand → migrate → contract (`.claude/rules/database.md` §19): **002 expands**
(new columns + widened status set), the **Task 5 pass** migrates the data, **003 contracts**
(normalizes any leftovers defensively, then adds the three validated CHECKs). Never edit an
applied migration (§18). 003 must be safe on ANY database state — including a restored old
dump that never saw the pass — hence its defensive normalization step.

**Invariants that must never break**
1. `SelfhealStore` stays the only writer; no `INSERT`/`UPDATE` outside it (test fixtures that
   already write raw SQL stay as they are — they are fixtures, not producers).
2. The fixer never judges itself: batteries run from **master's** files, the probe rerun stays
   in the conductor, the verifier keeps zero tools.
3. `settings.json` is unreachable: no door, no artifact kind, deny rule always on, watchman +
   sha lock. Nothing in this phase grants any path to it.
4. Reopening the global `doors` breaker stays the owner's alone — no code path sets
   `doors='open'`.
5. A finding is never in a state nothing reads (design S3 drain map).
6. `others/**` is never deleted by the machine (report-only).

---

## 3. External-API / ground-truth ledger

| Dep | What was proven | Source |
|---|---|---|
| **PostgreSQL 18 — `ALTER TABLE … ADD CONSTRAINT … NOT VALID`** | "the constraint is enforced for future operations"; it only skips the scan of existing rows and stays "not fully valid until a separate validation command is run"; adding a constraint takes ACCESS EXCLUSIVE | context7 `/websites/postgresql_18` → `https://www.postgresql.org/docs/18/sql-altertable.html` |
| **PostgreSQL 18 — `VALIDATE CONSTRAINT`** | full table scan under **SHARE UPDATE EXCLUSIVE** (does not block concurrent updates) | same source |
| **Consequence (decision C1)** | With ~165 rows, the scan is free and the lock irrelevant → **003 adds plain, immediately-validated constraints** after its own normalization step. `NOT VALID` is NOT used; no divergence between fresh and live databases. | derived from the two rows above |
| **Postgres constraint naming** | the 001 status CHECK is named `repairs_status_check` on BOTH the live DB and a fresh one — but 002 still DISCOVERS it via `pg_constraint` and fails loud if absent (never a hardcoded guess; hand-off gotcha) | `psql -d selfheal -c "SELECT conname… FROM pg_constraint WHERE conrelid='repairs'::regclass"` → `repairs_status_check`; RED probe 5 on a fresh DB → same |
| **asyncpg — CHECK violation class** | `asyncpg.CheckViolationError` (already the assertion used by `tests/tooling/selfheal/test_migrate.py:42`) | installed package + existing green test |
| **asyncpg — unique violation class** | `asyncpg.UniqueViolationError`, already caught in `store.insert_repair_seed:209` for seed idempotency | existing code |
| **Claude Code CLI — `--disallowedTools`** | `--disallowedTools, --disallowed-tools <tools...>` — "Comma or space-separated list of tool names to deny"; variadic, so today's `("--disallowedTools", *RULES)` argv shape is correct, and **per-launch variability is trivial** (argv is already built per repair in `build_fixer_launch`) — the design's second deferred fact is CLOSED | `claude --help` on this box |
| **Claude Code CLI version** | **2.1.220** — `launchers.py`'s docstring still says "Verified against 2.1.217 (2026-07-22)"; a passport line, re-stamped in Task 14 | `claude --version` |
| **No new third-party dependency** | this phase adds none: stdlib `json`/`subprocess`/`pathlib`/`datetime` + already-installed `asyncpg`, `structlog`, `hypothesis`, `pytest` | `pyproject.toml` unchanged by every task below |

**Internal facts every task depends on (read from the code this session, with file:line):**
- `store.record_attempt_result` OVERWRITES `action` with the fixer summary — `store.py:334`.
  Losing the prescription on the first green fix is exactly what `result_summary` prevents.
- `repair_queue._FETCH_OPEN` selects `probe`, `red_evidence` — never `action` —
  `repair_queue.py:17-24`. The empty `action` was NOT run 3's skip cause (design E2).
- `split_ready` launchability = `artifact_path is not None and parse_probe(probe) is not None` —
  `repair_queue.py:100-103`.
- `checker.run_checker` inserts `status=OPEN` with probe + artifact, **no action** —
  `checker.py:233-244`.
- `decoys.plant_decoys` inserts `status=OPEN` — `decoys.py:109-119`; the two live decoy files
  are `/root/selfheal-holdback/decoys/decoy-logging-pairing.md` and `decoy-timezone-registry.md`
  (outside git), and `_parse_decoy` returns `None` on a missing field → a decoy that fails the
  new contract silently disappears and the breaker self-test dies.
- `SEED_REPAIRS` is **28 seeds: 22 OPEN · 3 PROPOSAL · 3 WAITING**, none carrying a `probe` —
  `tests/tooling/selfheal/test_seed_repairs.py:23-29`. (The hand-off's "×12 sites" is wrong;
  the real count is 25 status-carrying seeds + 3 parked. Use 28/22/3/3.)
- `seed_estate._BATTERY` is a hand-transcribed frozenset of 5 hook names — `seed_estate.py:68-76`
  — and it is CORRUPT: `rules-gate.sh` has real battery-c coverage yet is absent from it.
- `interlocks.doors_open` is the ONLY door check — `interlocks.py:59-61`.
- `worktrees.cherry_pick_into_master` refuses on a dirty declared path and aborts on conflict —
  `worktrees.py:85-114`; `remove_fixer_worktree` deletes the BRANCH with `-D` —
  `worktrees.py:126-139` (the trial teardown must NOT reuse it).
- `conductor._run_workload` order: estate refresh → packages → checker → miner → works →
  deterministic retro → doors gate → owner-claim gate → decoys → repair loop —
  `conductor.py:374-464`.
- `session-start.sh` prints `selfheal: doors=closed open=41 unreviewed-fixed=22` today
  (ran it this session) — `.claude/hooks/session-start.sh:13`.
- Live DB right now: `open 41 · proposal 36 · fixed 22 · owner_reviewed 65 · reverted 1`
  (= 165 rows); `state` holds exactly ONE row, `doors=closed` (owner, 2026-07-28 19:18 UTC).

---

## 4. Clarify log — every ambiguity, closed

**C1 — How do the new CHECKs land without fighting live rows?**
Design §4.1 said `NOT VALID` → backfill → `VALIDATE`. That cannot work through this repo's
migration runner: it applies every unapplied file in one call, so a later `VALIDATE` file would
run seconds after the `ADD`, long before the Task 5 pass. **Resolution:** expand/migrate/contract
per `.claude/rules/database.md` §19 — **002** adds the columns and widens the status set (safe on
any state), the **Task 5 pass** does the judgment work, **003** first NORMALIZES any leftover
violator defensively (so a restored old dump is also safe) and then adds all three constraints
plain and immediately validated. Cost: nil (165 rows). Benefit: no `NOT VALID` divergence between
the live DB and a fresh test DB, and 003 is idempotent-safe standalone. Ground truth: §3 ledger
rows 1–3.

**C2 — Where does the `approved-config.sha256` lock stand once the hooks door opens?**
Not covered by the design. `test_settings_and_hooks_match_owner_approved_sha`
(`tests/test_selfheal_guards.py:73`) and `battery-b §3b` both pin a sha over
`settings.json` + `settings.local.json` + **every** `.claude/hooks/**/*.sh`. With the hooks door
open, every landed hook repair would leave the suite red and the ConfigChange watchman
false-blocking the owner's next settings change. **Resolution (three-part, derived from the
design's own logic, NOT a new policy):**
(a) The governed SET is unchanged — `settings.json` keeps its lock, and it stays unreachable
    (no artifact kind → no repair can ever declare it → diff-scope can never admit it).
(b) After a hook repair LANDS on master and its post-merge battery is green, the **conductor**
    (never the fixer) re-stamps the manifest with the existing `.claude/hooks/lib-config-sha.sh`
    and commits it as its own `chore(selfheal): re-stamp approved config after repair <id>`.
    The fixer cannot touch the file (outside its lease; the write-gate blocks it) and the
    diff-scope allowlist stays `{declared, tests/**}` — so the re-stamp cannot launder anything.
(c) An INTERACTIVE session editing a hook re-stamps by hand in the same commit; the doors-table
    row states it, and the guard test going red is the mechanism.
A red battery ⇒ the change is reverted ⇒ the bytes match the old stamp ⇒ nothing to re-stamp.
Task 15 owns (b); Task 20 owns the doors-table wording for (c).

**C3 — What exactly is a "door key", given that `Kind` has 7 members but the design lists 8 doors
(including `door_claude_md`) and prod artifacts share kinds with dev ones?**
`seed_estate` seeds root `CLAUDE.md` as `kind=brain, world=dev` and prod brains as
`kind=brain, world=prod`; it also seeds PROD rules and PROD skills
(`ai/common/rules/*.md`, `ai/surfaces/*/skills/*`) with the dev kinds. A kind-only map would
open the prod brain bundle through `door_rule`/`door_skill` — the exact thing the design forbids.
**Resolution:** the door key is a function of (kind, world):
```python
def door_key_for(kind: str, world: str) -> str:
    """The state key that gates repairs of one artifact class."""
    if world == "prod":
        return "door_brain"      # the whole prod bundle — closed until D16 probe banks
    if kind == "brain":
        return "door_claude_md"  # the dev brain IS root CLAUDE.md
    return f"door_{kind}"
```
Keys seeded: `door_brain=closed` · `door_memory=closed` · `door_claude_md=open` ·
`door_rule=open` · `door_skill=open` · `door_command=open` · `door_hook=open` ·
`door_package=open`. Exactly the design's eight.

**C4 — `conductor.py` is 987 lines and five changes add to it. What gives?**
The 1000-line cap is a shrink-only ratchet; the allowlist cannot grow. **Resolution:** Task 1
moves the Saturday-works leg (`build_retro_digest`, `_DIGEST_*` SQL, the three `_ingest_*`,
`_run_works` — `conductor.py:467-636`, ~170 lines) into a new `tooling/selfheal/engine/works.py`
as a PURE move (`/prove-pure-move`), leaving ~820 lines. Every later task's conductor delta is
then a handful of call-lines, because the battery protocol lives in `engine/batteries.py`
(Task 10) and the landing logic in `engine/worktrees.py` (Tasks 13/16). Budget the conductor at
≤900 lines when the phase ships; Task 20 verifies.

**C5 — `test_model_sql_sync.py` regex-parses ONLY `001_init.sql`. What after 002/003?**
Leaving it would pin a set that no longer exists and would silently rot with every future
migration. **Resolution:** Task 2 rewrites it to read the EFFECTIVE constraint from
`pg_constraint` after `run_selfheal_migrations(selfheal_pool)` — the real contract, immune to
migration count. It keeps the same parametrized shape and gains `CloseLabel` in Task 6.

**C6 — Who writes the friction row's identity when a session journals without an artifact?**
Design §4.4 leaves the artifact-less case as "a plain proposal". **Resolution:** the friction
lane keys on `(artifact_id, repair_class)`; when `artifact_id IS NULL` the identity does not
exist, so `journal` falls back to today's behaviour — a plain `proposal` insert deduplicated by
`seed_key` (`sha1(trigger+evidence)`), with `meta.hits` absent. The report lists such rows under
"unequipped observations"; the retro clusters them.

**C7 — Two sessions journal the same friction at the same moment.**
A naive read-modify-write on `meta.hits` loses a hit. **Resolution:** the increment happens in
ONE store method inside a transaction with `SELECT … FOR UPDATE` on the target row. Volume is a
few rows a week; the lock is free.

**C8 — Where does the report's "failed" number come from?** `runs` stores planned/done/skipped
only. **Resolution:** the session-start line and the chat report both derive per-run numbers from
`repairs WHERE run_id = N`: done = `status='fixed'`, failed = `status='waiting'`,
reverted = `status='reverted'`; skipped comes from `runs.skipped`. One SELECT, numbers only
(D27.3: the hook line NEVER prints DB free text).

**C9 — `Decoy` rows must satisfy the new contract without revealing they are decoys.**
`_NEUTRAL_CLASS = "wording"` already keeps the row neutral. **Resolution:** `Decoy` gains a
required `action:` field parsed from the file, and the two live files under
`/root/selfheal-holdback/decoys/` gain a plausible, decoy-neutral action line. A decoy file
missing `action:` stays unparseable (existing loud warning) — fail-closed, unchanged.

**C10 — Does the trial branch need a worktree?** Cherry-picking into a branch that is not
checked out needs plumbing. **Resolution:** at run start (while `trial_runs_left > 0`) the
conductor creates ONE trial worktree from CURRENT master on `selfheal/trial-run-<run_id>` and
lands every green repair there; master is untouched. At close-out the WORKTREE is removed and
the BRANCH is kept (the report names it) — so trial teardown must NOT call
`remove_fixer_worktree`, which deletes the branch with `git branch -D`.

**C11 — Which battery covers a shared `lib-*.sh`?** They are not wired in settings.json, so the
"every wired hook has a battery" rule does not reach them. **Resolution:** the manifest's
coverage universe is `wired(settings.json) ∪ delegated(referenced by another hook)` — the same
two-part definition `tests/test_hook_wiring_drift.py:46` already uses for "wired" — and each lib
is listed with the battery of the hook that sources it (`lib-git-classify.sh` → battery-c 17b/17c,
`lib-config-sha.sh` → battery-b 3/3b, `lib-checkout-claim.sh` → the new checkout-claim battery).
The `uncovered` allowlist ships EMPTY, so the shrink-only rule means it can never grow.

**C12 — Does the phase need `doors='open'` to run?** No. Migrations, the pass, the batteries and
every test run with `doors=closed`. The breaker-scope carve-out
(`.claude/rules/selfheal.md` §Circuit breaker → SCOPE) covers the cycle's own deliverables,
including this phase's rule and hook edits, which the owner's design approval already authorized
(hand-off LOCKED decisions). **Nothing in this phase opens the doors.**

*Nothing open.*

---

## 5. File map + task graph

### 5.1 Every file this phase creates or changes, and what it is responsible for

**Created**
| File | Responsibility | Task |
|---|---|---|
| `tooling/selfheal/engine/works.py` | the Saturday works leg (digest → three LLM legs → ingest verbs) | T1 · T19 |
| `tooling/selfheal/engine/batteries.py` | the battery contract: manifest, runner, the dual-rerun judge, the weekly sweep | T10 · T14 · T17 |
| `tooling/selfheal/db/migrations/002_f5a_expand.sql` | new lifecycle columns + the `closed` status | T2 |
| `tooling/selfheal/db/migrations/003_f5a_contract.sql` | normalize leftovers, then the three CHECK laws | T6 |
| `tooling/selfheal/batteries/manifest.json` | coverage ground truth: hook → battery + scenario count | T10–T12 |
| `tooling/selfheal/batteries/battery-checkout-claim.sh` | the 9 claim scenarios | T11 |
| `tooling/selfheal/batteries/battery-git-guards.sh` | push / dangerous-git / reviewer-worktree gates | T12 |
| `tooling/selfheal/batteries/battery-gates.sh` | selfverify / selfcheck-stamp / agent-model-tag gates | T12 |
| `tooling/selfheal/batteries/battery-info.sh` | skill-eval smoke | T12 |
| `tests/tooling/selfheal/engine/test_works.py` · `test_batteries.py` | their unit homes | T1 · T10 |
| `others/f5a-resort/{decisions.json,apply.py,before.sql}` | the one-time pass (throwaway, gitignored) | T5 |

**Changed** (responsibility unchanged — each grows one seam)
| File | What grows | Task |
|---|---|---|
| `tooling/selfheal/model.py` | `RepairStatus.CLOSED`, `CloseLabel`, minus `OWNER_REVIEWED` | T2 · T6 |
| `tooling/selfheal/store.py` | `RepairSeed.action`, `result_summary`, close/equip/report methods, friction bump | T3 · T7 · T18 |
| `tooling/selfheal/checker.py` | action templates + the unreported-run finding | T4 · T17 |
| `tooling/selfheal/retro.py` | the two expiry drains | T8 |
| `tooling/selfheal/journal.py` | the two lanes + the distinct-day merge | T7 |
| `tooling/selfheal/seed_repairs.py` | 22 OPEN seeds → PROPOSAL | T4 |
| `tooling/selfheal/seed_estate.py` | `has_battery` from the manifest; the eight door state rows | T9 · T10 |
| `tooling/selfheal/engine/decoys.py` | `Decoy.action` | T4 |
| `tooling/selfheal/engine/repair_queue.py` | kind/world/battery columns, `SkippedRepair`, door-aware `split_ready` | T9 |
| `tooling/selfheal/engine/interlocks.py` | `DOOR_KEYS`, `door_key_for`, `load_door_map` | T9 |
| `tooling/selfheal/engine/launchers.py` | `deny_rules_for`, the retro prompt's new schema, the CLI-version passport | T14 · T19 |
| `tooling/selfheal/engine/worktrees.py` | diff-scope, trial branch/worktree, revert, config re-stamp | T13 · T15 · T16 |
| `tooling/selfheal/engine/conductor.py` | call-lines only: battery leg · trial landing · sweep · report flag · per-reason skips | T1 · T9 · T14–T18 |
| `.claude/hooks/session-start.sh` | the pending-report line + the renamed counter | T18 |
| `.claude/approved-config.sha256` | re-stamped after the hook edit | T18 |
| `tooling/selfheal/batteries/battery-{b,c,compaction}.sh` | `HOOKS_DIR` parameterization + the new session-start strings | T12 · T18 |
| `.claude/rules/selfheal.md` · `.claude/rules/process.md` · `CLAUDE.md` · `harden-skill/{SKILL,hooks,gates}.md` | the hooks door says one thing everywhere; §Report | T18 · T20 |
| `.claude/commands/process-retro.md` | the DB-era contract | T19 |
| `docs/system/tooling/selfheal.md` | the spec catches up with the code | T20 |
| `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` | four supersede pointers | T20 |
| `tests/**` (14 files, each named in its task) | fixtures conform; new drift-locks | T2–T20 |

### 5.2 Task graph

Dependency order. `[P]` = independent of its neighbours and safe to interleave.
**Execute session A: Tasks 1–9 (the lifecycle).  Execute session B: Tasks 10–20 (the hooks door,
the trial, the report, the sync).** Each task ends in its OWN commit.

```
T1 works.py extraction (unblocks the size cap)
 └─ T2 migration 002 + model + sync-test rewrite
     └─ T3 store: result_summary + close/equip/report methods
         ├─ T4 writer conformance (checker · decoys · seeds · fixtures)
         │   └─ T5 one-time re-sort pass (live DB)
         │       └─ T6 migration 003 (the three CHECKs)
         │           ├─ T7 journal lanes + friction counter      [P]
         │           └─ T8 retro expiry drains                   [P]
         └─ T9 per-kind doors (queue · interlocks · conductor)
             └─ T10 battery manifest + engine/batteries.py
                 ├─ T11 battery-checkout-claim.sh                [P]
                 ├─ T12 git-guards + gates + info batteries      [P]
                 └─ T13 diff-scope validation at landing         [P]
                     └─ T14 conductor battery leg + per-kind deny rules
                         └─ T15 post-merge belt + auto-revert + re-stamp
                             ├─ T16 trial mode                   [P]
                             └─ T17 Saturday battery sweep + checker finding
                                 └─ T18 the report (flag · hook · rule · batteries)
                                     │   (needs T17's _Tally.sweep_findings)
                                     └─ T19 retro contract rewrite
                                         └─ T20 prose/spec/guards sync + knowledge-sync
```

---

## 6. Tasks

> **Every task's commit is pre-authorized** (`.claude/rules/process.md` — Execute checkpoint
> commits). Never ask. Message shape: `f5a(T<n>): <what>`.
> **Run loop while developing:** `pytest tests/tooling/selfheal tests/test_selfheal_guards.py -q`.
> **Any green/done claim:** the full `pytest tests/`.

---

### Task 1 — Extract the Saturday works leg into `engine/works.py` (pure move)

**Why:** `conductor.py` is 987/1000 lines; five later tasks add to it (C4).

**Files**
- NEW `tooling/selfheal/engine/works.py`
- EDIT `tooling/selfheal/engine/conductor.py` (delete the moved block, import from the new module)
- EDIT `tests/tooling/selfheal/engine/test_conductor.py:797,801` (the two
  `conductor_mod.build_retro_digest` references)
- NEW `tests/tooling/selfheal/engine/test_works.py` (move the digest test there)

**Interfaces (moved verbatim, signatures unchanged)**
```python
# tooling/selfheal/engine/works.py
_DIGEST_ROWS: str
_DIGEST_MEDIANS: str
_DIGEST_MAX_ROWS: int
_DIGEST_MAX_CHARS: int
def build_retro_digest(rows: Sequence[asyncpg.Record],
                       medians: Sequence[asyncpg.Record]) -> str: ...
async def ingest_retro(store: SelfhealStore, items: list[dict[str, object]],
                       run_id: int) -> int: ...
async def ingest_mock_sync(store: SelfhealStore, items: list[dict[str, object]],
                           run_id: int) -> int: ...
async def ingest_checkup(store: SelfhealStore, items: list[dict[str, object]],
                         run_id: int) -> int: ...
async def run_works(config: ConductorConfig, store: SelfhealStore,
                    pool: asyncpg.Pool, run_id: int, tally: _Tally) -> None: ...
```
The three `_ingest_*` lose their leading underscore (they cross a module boundary now); that
rename is the ONLY textual change and it is mechanical. `run_works` needs `ConductorConfig` and
`_Tally`, which live in `conductor.py` — import them under `if TYPE_CHECKING:` and annotate with
string forms to avoid a circular import at runtime; `conductor.py` imports `run_works` normally.

**TDD steps**
1. `uv run pytest tests/tooling/selfheal/engine/test_conductor.py -q` → note the pass count
   (baseline).
2. Create `works.py` with the block moved verbatim (only the three underscore-prefixed names
   change and the `if TYPE_CHECKING` import is added).
3. In `conductor.py`: delete lines 467–636 (the `# --- Saturday works (ф4) ---` block through the
   end of `_run_works`), add `from tooling.selfheal.engine.works import run_works`, and change
   the call at old line 430 to `await run_works(config, store, pool, run_id, tally)`.
4. Move `test_retro_digest_holds_100_rows_before_truncating` (+ its `_rows` helper) from
   `test_conductor.py` into the new `tests/tooling/selfheal/engine/test_works.py`, importing
   `build_retro_digest` from `works`.
5. Run `/prove-pure-move` on the pair (`conductor.py` → `works.py`) and paste its
   line-multiset verdict into the commit body.
6. `uv run pytest tests/tooling/selfheal -q` → expect the SAME pass count as step 1 (plus the
   moved test in its new home).
7. `uv run python -c "from pathlib import Path; print(len(Path('tooling/selfheal/engine/conductor.py').read_text().splitlines()))"`
   → expect **< 830**.
8. Commit: `f5a(T1): move the Saturday works leg to engine/works.py (pure move)`.

**Definition of Done** — `conductor.py` < 830 lines; `works.py` exists; `pytest tests/` green;
`/prove-pure-move` verdict recorded in the commit body; zero behaviour change.

**Risk / rollback** — a circular import between `conductor` and `works`. Rollback: `git revert`;
the move is self-contained.

---

### Task 2 — Migration 002 (EXPAND) + model + the sync-test rewrite

**Files**
- NEW `tooling/selfheal/db/migrations/002_f5a_expand.sql`
- EDIT `tooling/selfheal/model.py` (`RepairStatus.CLOSED`, new `CloseLabel`)
- EDIT `tests/tooling/selfheal/test_model_sql_sync.py` (rewrite — C5)
- EDIT `tests/tooling/selfheal/test_migrate.py` (`applied == 1` → `== 2`, twice)

**The migration (exact content)**
```sql
-- selfheal 002 (f5a EXPAND): lifecycle columns + the `closed` status.
-- Contract CHECKs land in 003, AFTER the one-time re-sort pass (database.md §19).
ALTER TABLE repairs ADD COLUMN result_summary text;
ALTER TABLE repairs ADD COLUMN close_label text;
ALTER TABLE repairs ADD COLUMN close_reason text;

-- 001 named its status CHECK implicitly. DISCOVER it — never guess the name.
DO $$
DECLARE con text;
BEGIN
    SELECT conname INTO con FROM pg_constraint
     WHERE conrelid = 'repairs'::regclass AND contype = 'c'
       AND pg_get_constraintdef(oid) LIKE '%owner_reviewed%';
    IF con IS NULL THEN
        RAISE EXCEPTION 'selfheal 002: no repairs status CHECK carrying owner_reviewed';
    END IF;
    EXECUTE format('ALTER TABLE repairs DROP CONSTRAINT %I', con);
END $$;

ALTER TABLE repairs ADD CONSTRAINT chk_repairs_status CHECK (status IN
    ('open', 'fixed', 'owner_reviewed', 'reverted', 'waiting', 'proposal',
     'closed'));
```

**model.py**
```python
class RepairStatus(StrEnum):
    OPEN = "open"
    FIXED = "fixed"
    OWNER_REVIEWED = "owner_reviewed"   # removed in 003 (f5a contract step)
    REVERTED = "reverted"
    WAITING = "waiting"
    PROPOSAL = "proposal"
    CLOSED = "closed"


class CloseLabel(StrEnum):
    """Why a repair row is terminal — DB-CHECKed from migration 003."""

    BECAME_TASK = "became_task"
    REJECTED = "rejected"
    OBSOLETE = "obsolete"
```

**The sync-test rewrite** — replace the `_SQL`/`_check_values` regex pair with a DB read:
```python
async def _check_values(pool: asyncpg.Pool, table: str, column: str) -> set[str]:
    """The EFFECTIVE CHECK list after every migration — the real contract."""
    definition: str | None = await pool.fetchval(
        "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE conrelid = $1::regclass AND contype = 'c' "
        "AND pg_get_constraintdef(oid) LIKE '%' || $2 || ' = ANY%'",
        table,
        column,
    )
    assert definition is not None, f"no CHECK list for {table}.{column}"
    return set(re.findall(r"'([a-z_]+)'", definition))
```
Each parametrized case becomes `async def test_enum_matches_sql_check(selfheal_pool, …)` with
`await run_selfheal_migrations(selfheal_pool)` first. Keep all seven existing rows.

**TDD steps**
1. RED (already proven this session — RED probe): a fresh DB applies **1** migration, has no
   `close_label`/`close_reason`/`result_summary` column, and REJECTS `status='closed'` with
   `asyncpg.CheckViolationError`. Reproduce:
   `set -a && . ./.env.test && set +a && uv run pytest tests/tooling/selfheal/test_migrate.py -q`
   after changing `applied == 1` to `== 2` → expect **FAIL** (`assert 1 == 2`).
2. Write `002_f5a_expand.sql`; re-run → PASS.
3. Add a new test to `test_migrate.py`:
   ```python
   async def test_closed_status_is_accepted_after_002(
       selfheal_pool: asyncpg.Pool,
   ) -> None:
       await run_selfheal_migrations(selfheal_pool)
       rid = await selfheal_pool.fetchval(
           "INSERT INTO repairs (found_by, status) VALUES ('checker', 'closed') "
           "RETURNING id"
       )
       assert rid is not None
   ```
   → run THIS FILE ONLY (`uv run pytest tests/tooling/selfheal/test_migrate.py -q`): PASS. The
   DB is now ahead of the enum, so `test_model_sql_sync.py` is legitimately RED between this
   step and the next — that is the expand step, not a defect. Do not run the full suite here.
4. Edit `model.py`; rewrite `test_model_sql_sync.py`; run
   `uv run pytest tests/tooling/selfheal/test_model_sql_sync.py tests/tooling/selfheal/test_migrate.py -q`
   → all PASS (`RepairStatus` now has 7 members, matching the 7-value CHECK).
5. `uv run pytest tests/ -q` → green.
6. Commit: `f5a(T2): migration 002 expands the repairs lifecycle (columns + closed)`.

**Definition of Done** — a fresh DB applies 2 migrations; `repairs` has `result_summary`,
`close_label`, `close_reason`; `status='closed'` inserts; `CloseLabel` exists; the sync test
reads `pg_constraint` and passes for all seven enums.

**Risk / rollback** — the DO-block finds no constraint on a hand-modified DB → it RAISEs and the
migration transaction rolls back with a named error (intended, fail-loud). Rollback: the
migration is additive; `git revert` + `DELETE FROM applied_migrations WHERE filename='002_f5a_expand.sql'`
plus dropping the three columns, only if the live DB must go back.

---

### Task 3 — Store: `result_summary`, `RepairSeed.action`, close / equip / report methods

**Files** — `tooling/selfheal/store.py`, `tooling/selfheal/engine/conductor.py` (3 call sites),
`tests/tooling/selfheal/test_store.py`, `tests/tooling/selfheal/engine/test_store_engine.py`

**Interfaces**
```python
# store.py — consumes: a repair id + validated text; produces: DB rows.
AttemptStatus = Literal["open", "fixed", "reverted", "waiting"]  # owner_reviewed gone

@dataclass(frozen=True, slots=True)
class RepairSeed:
    ...
    action: str | None = None        # the PRESCRIPTION, written when queued
    ...

@dataclass(frozen=True, slots=True)
class AttemptResult:
    ...
    result_summary: str | None = None   # was `action`; the fixer's after-summary
    ...

class SelfhealStore:
    async def close_repair(
        self, repair_id: int, *, label: CloseLabel, reason: str
    ) -> None: ...
    async def equip_repair(
        self, repair_id: int, *, action: str, probe: str
    ) -> bool: ...        # True when the row moved; promotes a ripe proposal to open
    async def mark_report_shown(self, run_id: int) -> int: ...  # rows stamped
```
- `_INSERT_REPAIR` gains the `action` column (`$9`), value `_clean(seed.action)`.
- `record_attempt_result` writes `result_summary = $8` and **never** touches `action`.
- `close_repair` sets `status='closed', close_label, close_reason, updated_at=now()`.
- `equip_repair` writes `action`+`probe` and, when the row is a `proposal` whose
  `meta.hits >= 3` AND it has an `artifact_id`, flips `status` to `open` in the same statement
  (`CASE WHEN … THEN 'open' ELSE status END`) — "equipping a ripe row auto-promotes" (§4.4).
- `mark_report_shown` runs ONE transaction: stamp `meta.reported_at` on that run's repairs,
  `INSERT` the `report_shown` metric (`scope='estate'`), `DELETE FROM state WHERE
  key='report_pending_run'`. Clearing IS the stamp (design G4) — they cannot separate.

**TDD steps**
1. Write the failing tests first in `tests/tooling/selfheal/test_store.py`:
   - `test_record_attempt_result_never_overwrites_the_prescription` — seed a row with
     `action="do X"`, record a green attempt with `result_summary="I did Y"`, assert
     `action == "do X"` and `result_summary == "I did Y"`.
   - `test_close_repair_requires_label_and_reason` — after `close_repair(...,
     label=CloseLabel.OBSOLETE, reason="proved gone at abc123")`, assert the three columns.
   - `test_equip_repair_promotes_a_ripe_proposal` — a `proposal` with `meta={'hits': 3}` and an
     artifact → `equip_repair` returns True and `status == 'open'`.
   - `test_equip_repair_leaves_an_unripe_proposal_alone` — `meta={'hits': 1}` → still `proposal`.
   - `test_mark_report_shown_stamps_and_clears_atomically` — set the state key, insert two
     `fixed` rows for the run, call it, then assert `reported_at` on both, one `report_shown`
     metric row, and `get_state('report_pending_run') is None`.
   Run → FAIL (`AttributeError: 'SelfhealStore' object has no attribute 'close_repair'`).
2. Implement in `store.py`; re-run → PASS.
3. Update the three `AttemptResult(... action=...)` call sites in `conductor.py`
   (`_verify_and_land` red path, green path, `_demote`) to `result_summary=...`; update
   `tests/tooling/selfheal/engine/test_store_engine.py:75`.
4. `uv run pytest tests/ -q` → green.
5. Commit: `f5a(T3): action is the prescription; result_summary takes the fixer summary`.

**Definition of Done** — a green attempt leaves `action` intact; `close_repair` /
`equip_repair` / `mark_report_shown` exist and are covered; `AttemptStatus` no longer names
`owner_reviewed`.

**Risk / rollback** — a missed `action=` call site fails mypy immediately (the field is gone).
Rollback: `git revert`.

---

### Task 4 — Writer conformance: checker · decoys · seeds · every test fixture

**Files** — `tooling/selfheal/checker.py`, `tooling/selfheal/engine/decoys.py`,
`tooling/selfheal/seed_repairs.py`, `/root/selfheal-holdback/decoys/*.md` (outside git),
`tests/tooling/selfheal/test_checker.py`, `tests/tooling/selfheal/test_seed_repairs.py`,
`tests/tooling/selfheal/test_store.py`, `tests/tooling/selfheal/engine/test_conductor.py`,
`tests/tooling/selfheal/engine/test_repair_queue.py`,
`tests/tooling/selfheal/engine/test_store_engine.py`,
`tests/tooling/selfheal/engine/test_decoys.py`

**What changes**
1. **Checker** — `RotFinding` gains `action: str`; the two builders fill it beside the existing
   probe templates (`checker.py:146-184`), same f-string mechanics:
   - symbol_drift: `f"Repoint or drop the stale citation `{cited}` in {row.path}; if the target moved, cite its new path."`
   - ttl_expired: `f"Re-verify {row.path} against its truth sources, then restamp verified_version/verified_at."`
   `run_checker` passes `action=finding.action` into `RepairSeed`.
2. **Decoys** — `Decoy` gains `action: str`; `_parse_decoy` reads an `action: ` prefix and
   returns `None` when it is missing (existing fail-closed shape); `plant_decoys` passes it.
   Then edit the two live files on the box:
   `/root/selfheal-holdback/decoys/decoy-logging-pairing.md` →
   `action: Name the guard test that rejects an unpaired flow, or demote the promise to guidance.`
   `/root/selfheal-holdback/decoys/decoy-timezone-registry.md` →
   `action: Add the selfheal machine's row to the timezone registry table (which clock the Saturday engine runs on).`
   (Decoy-neutral wording — nothing in the row may say "decoy".)
3. **`seed_repairs.py`** — flip all **22** `RepairStatus.OPEN` seeds to `RepairStatus.PROPOSAL`
   (they are historical observations, not launchable work — design §4.2); the 3 PROPOSAL and 3
   WAITING seeds are unchanged. The live DB is untouched (seed_key idempotency).
4. **Test fixtures** — every fixture that inserts an `open` row gains `action=` (+ a probe and
   artifact where missing), or moves to `proposal`:
   `test_store.py::_repair` (add `action="fix the thing"`, `probe="cmd: true"`, keep
   `artifact_path` param) · `test_conductor.py::_seed_repair` · `test_repair_queue.py` (2 seeds)
   · `test_store_engine.py` (2 seeds — the probe-column one and the decoy one; give the decoy
   fixture an artifact too) · `test_checker.py:246`.
   `tests/tooling/selfheal/test_migrate.py:44`'s raw insert is a CHECK probe and stays.

**TDD steps**
1. Write the shape assertions first:
   - `test_checker.py`: `test_every_rot_finding_carries_an_action` — `scan_artifact` output, all
     findings have a non-empty `action`. Run → FAIL (`AttributeError: 'RotFinding' object has
     no attribute 'action'`).
   - `test_decoys.py`: `test_decoy_without_an_action_is_unparseable` + `test_parsed_decoy_carries_its_action`.
   - `test_seed_repairs.py`: change `test_seed_data_shape` to
     `{RepairStatus.PROPOSAL: 25, RepairStatus.WAITING: 3}` and add
     `assert not [s for s in SEED_REPAIRS if s.status is RepairStatus.OPEN]`. Run → FAIL.
2. Implement each; re-run each file → PASS.
3. Fix the fixtures listed above; `uv run pytest tests/ -q` → green.
4. Verify the two holdback files by hand:
   `uv run python -c "from tooling.selfheal.engine.decoys import load_decoys; from pathlib import Path; print([(d.name, bool(d.action)) for d in load_decoys(Path('/root/selfheal-holdback'))])"`
   → expect `[('logging-pairing', True), ('timezone-registry', True)]`.
5. Commit: `f5a(T4): every producer of a queued row writes its prescription`.

**Definition of Done** — no producer in `tooling/selfheal/**` can mint an `open` row without
`action` + `probe` + artifact; `load_decoys` returns 2 decoys, both with actions; `pytest tests/`
green.

**Risk / rollback** — a missed producer only surfaces at Task 6 (the CHECK). Mitigation: Task 6
step 1 re-greps `RepairStatus.OPEN` across `tooling/` and asserts the list is exactly
`{checker.py, decoys.py}`.

---

### Task 5 — The one-time re-sort pass over the LIVE selfheal DB

**Nature:** judgment work (a Claude session reading 128 rows), applied mechanically. Throwaway
artifacts live under `others/` (gitignored — verified `.gitignore:5,34`). **Not a test task** —
its Definition of Done is DB state plus a journal row.

**Files** — `others/f5a-resort/decisions.json` (the judgment, reviewable) ·
`others/f5a-resort/apply.py` (the mechanical applier, goes through `SelfhealStore`) ·
one journal row · one metrics row. Nothing enters git.

**Protocol (follow exactly)**
1. **Snapshot first:** `pg_dump selfheal > others/f5a-resort/before.sql` — the rollback.
2. Export the three cohorts:
   ```bash
   psql -d selfheal -tAc "SELECT json_agg(row_to_json(r)) FROM (
     SELECT id, status, repair_class, artifact_id, probe, action, red_evidence
     FROM repairs WHERE status IN ('owner_reviewed','open','fixed') ORDER BY id) r" \
     > others/f5a-resort/rows.json
   ```
3. **Re-verify, row by row** — `docs/development/selfheal-f5a-input.md` §3c is INPUT, not gospel
   (design §4.3; the input's own triage was corrected once already — rows 21/103/112 were
   "already fixed" until a second look found the mechanism unarmed). For each of the 65
   `owner_reviewed` rows, open the claim it rests on and check it against the CURRENT tree
   (the file, the line, the commit). Then classify:
   - verified already fixed → `closed(obsolete, "<proof: file:line or commit sha>")`
   - subsumed by other work → `closed(became_task, "clustered into repair N" | "<commit sha>")`
   - **needs the owner or a closed door → `proposal`. NEVER `closed`** (design G5: the ~23
     owner-class rows must stay alive and retro-visible).
   - machine-doable → `open` WITH an `action` and a parseable `probe` written by this pass.
4. The 41 `open` rows: write an `action` for each (38 have none); the 2 without an artifact and
   the 2 without a parseable probe get equipped, or demoted to `proposal` when they cannot be.
5. ~~The 22 `fixed` rows: `result_summary := action`; `action` := a one-line reconstructed
   prescription where the evidence supports one, else NULL (the CHECK binds `open` only).~~
   **AMENDED at Execute 2026-07-28 — this step MOVED to migration 003 (Task 6).** The step as
   written is self-contradictory: it prescribes a column-to-column move for which no store
   method exists, while §T5.6 forbids raw SQL ("the sanitize choke point owns every text
   value"). Adding a permanent store method for a one-time migration would leave dead code
   forever. Resolution: 003 does it, in the same defensive-normalization block as its other
   `UPDATE`s — (a) it is schema-era data normalization, which is exactly what
   expand → migrate → contract calls for; (b) it is idempotent
   (`WHERE status='fixed' AND action IS NOT NULL AND result_summary IS NULL`); (c) it makes a
   restored pre-f5a dump correct WITHOUT re-running the pass — the same argument 003 already
   uses for its other normalizations; (d) no NEW text enters the DB, so the choke point is not
   in play at all. `action` is left NULL afterwards: the CHECK binds `open` only, and inventing
   a "reconstructed prescription" for a row that is already fixed would be fabricated evidence.
6. Record every decision in `decisions.json` as
   `{"id": N, "to": "closed|open|proposal", "label": "...", "reason": "...", "action": "...", "probe": "..."}`,
   then apply with `apply.py`, which calls `store.close_repair` / `store.equip_repair` /
   `store.merge_repair_meta` — **never raw SQL** (the sanitize choke point owns every text value).
7. Journal the pass:
   ```bash
   uv run python -m tooling.selfheal.journal --trigger doc-miss \
     --evidence "f5a one-time re-sort: 65 owner_reviewed re-sorted (X obsolete / Y became_task / Z back to proposal), 41 open equipped or demoted, 22 fixed migrated to result_summary. Decisions: others/f5a-resort/decisions.json" \
     --artifact tooling/selfheal/store.py --class lifecycle_migration
   ```
8. Verify the end state:
   ```bash
   psql -d selfheal -c "SELECT status, count(*) FROM repairs GROUP BY 1 ORDER BY 2 DESC"
   psql -d selfheal -c "SELECT count(*) AS unlaunchable_open FROM repairs
     WHERE status = 'open'
       AND (action IS NULL OR action = '' OR artifact_id IS NULL
            OR probe IS NULL
            OR (probe NOT LIKE 'cmd: %' AND probe NOT LIKE 'text: %'))"
   psql -d selfheal -c "SELECT count(*) AS unreasoned_closed FROM repairs
     WHERE status = 'closed'
       AND (close_label IS NULL OR close_reason IS NULL OR close_reason = '')"
   psql -d selfheal -c "SELECT count(*) AS graveyard FROM repairs
     WHERE status = 'owner_reviewed'"
   ```
   (`probe IS NULL` must be its OWN disjunct — `NULL NOT LIKE '…'` is NULL, not TRUE, so a
   probeless row would otherwise slip past the count. The same shape appears in migration 003.)
   → the last three counts must ALL be **0**.

**Definition of Done** — `owner_reviewed` count is 0; every `open` row is launchable; every
`closed` row carries a label and a non-empty reason; `before.sql` exists; the journal row exists;
the pass summary is ready for the next report (Task 18 renders it).

**Risk / rollback** — a wrong close hides a live finding. Mitigations: the owner-class cohort is
never closed (step 3); every close states its proof; `before.sql` restores everything
(`psql -d selfheal < others/f5a-resort/before.sql` after a `DROP`/`CREATE`); the pass summary
reaches the owner in the next chat report for post-hoc veto.

---

### Task 6 — Migration 003 (CONTRACT): normalize, then the three CHECKs

**Files** — NEW `tooling/selfheal/db/migrations/003_f5a_contract.sql` · EDIT
`tooling/selfheal/model.py` (drop `OWNER_REVIEWED`) · EDIT `tooling/selfheal/store.py`
(no change needed — `AttemptStatus` already lost it in T3) · EDIT
`tests/tooling/selfheal/test_migrate.py` (`applied == 3`) · EDIT
`tests/tooling/selfheal/test_model_sql_sync.py` (add the `CloseLabel` row) ·
EDIT `tests/tooling/selfheal/test_packages.py:774-788` (the `owner_reviewed` retirement test)

**The migration (exact content)**
```sql
-- selfheal 003 (f5a CONTRACT): normalize any leftovers, then bind the laws.
-- Safe on ANY state — including a restored dump that never saw the f5a pass.
UPDATE repairs
   SET status = 'closed',
       close_label = 'obsolete',
       close_reason = 'auto-migrated by 003: consumed by a retro before the '
                      'f5a lifecycle; the original outcome was never recorded',
       updated_at = now()
 WHERE status = 'owner_reviewed';

UPDATE repairs
   SET status = 'proposal', updated_at = now()
 WHERE status = 'open'
   AND (action IS NULL OR action = '' OR artifact_id IS NULL
        OR probe IS NULL
        OR (probe NOT LIKE 'cmd: %' AND probe NOT LIKE 'text: %'));

UPDATE repairs
   SET close_label = coalesce(close_label, 'obsolete'),
       close_reason = coalesce(nullif(close_reason, ''),
                               'auto-migrated by 003: no reason recorded')
 WHERE status = 'closed';

-- Moved here from Task 5 step 5 (amended at Execute): `action` is the
-- prescription, so a fixed row's old fixer summary belongs in result_summary.
UPDATE repairs
   SET result_summary = action, action = NULL
 WHERE status = 'fixed' AND action IS NOT NULL AND result_summary IS NULL;

ALTER TABLE repairs DROP CONSTRAINT chk_repairs_status;
ALTER TABLE repairs ADD CONSTRAINT chk_repairs_status CHECK (status IN
    ('open', 'fixed', 'reverted', 'waiting', 'proposal', 'closed'));

ALTER TABLE repairs ADD CONSTRAINT chk_open_launchable CHECK (
    status <> 'open' OR (
        action IS NOT NULL AND action <> ''
        AND artifact_id IS NOT NULL
        AND (probe LIKE 'cmd: %' OR probe LIKE 'text: %')));

ALTER TABLE repairs ADD CONSTRAINT chk_closed_reasoned CHECK (
    status <> 'closed' OR (
        close_label IN ('became_task', 'rejected', 'obsolete')
        AND close_reason IS NOT NULL AND close_reason <> ''));
```

**TDD steps**
1. RED, already proven this session (RED probe 2): a fresh DB **accepts**
   `INSERT INTO repairs (found_by, status, red_evidence) VALUES ('checker','open','e')`.
   Write the contract tests in `tests/tooling/selfheal/test_migrate.py` and run them BEFORE
   writing 003 → all FAIL:
   ```python
   async def test_unlaunchable_open_row_is_refused(selfheal_pool) -> None:
       await run_selfheal_migrations(selfheal_pool)
       with pytest.raises(asyncpg.CheckViolationError):
           await selfheal_pool.execute(
               "INSERT INTO repairs (found_by, status, red_evidence) "
               "VALUES ('checker', 'open', 'e')"
           )

   async def test_closed_row_without_a_reason_is_refused(selfheal_pool) -> None: ...
   async def test_owner_reviewed_is_no_longer_a_status(selfheal_pool) -> None: ...
   async def test_003_normalizes_a_pre_existing_owner_reviewed_row(selfheal_pool) -> None:
       # apply 001+002 only, insert an owner_reviewed row, then apply 003 and
       # assert it became closed(obsolete, <reason>) instead of failing.
   ```
   The last one needs 003 withheld: copy `003_f5a_contract.sql` to a tmp path, monkeypatch
   `tooling.selfheal.db.migrate._MIGRATIONS_DIR` to a tmp dir holding 001+002, insert the row,
   then add 003 to that dir and re-run. (`monkeypatch.setattr` on the module constant.)
2. Write `003_f5a_contract.sql`; re-run → PASS.
3. Grep-check the producers before trusting the CHECK:
   `grep -rn "RepairStatus.OPEN" tooling/` → must be exactly `checker.py` and `engine/decoys.py`.
4. Drop `OWNER_REVIEWED` from `model.py`; add `(CloseLabel, "repairs", "close_label")` to the
   sync test's parametrize list; fix `test_packages.py:774-788` to retire via `close_repair`
   (`label=CloseLabel.REJECTED`) and assert the row stays closed.
5. `uv run pytest tests/ -q` → green.
6. Apply to the LIVE DB and prove it — `seed_estate`'s `_main` calls
   `run_selfheal_migrations` before anything else, so it is the migration entry point:
   ```bash
   uv run python -m tooling.selfheal.seed_estate
   psql -d selfheal -c "SELECT conname, convalidated FROM pg_constraint \
     WHERE conrelid='repairs'::regclass AND conname LIKE 'chk_%' ORDER BY conname"
   ```
   → three rows (`chk_closed_reasoned`, `chk_open_launchable`, `chk_repairs_status`), all
   `convalidated = t`.
7. Commit: `f5a(T6): the DB refuses an unlaunchable open row and an unreasoned close`.

**Definition of Done** — S1 holds mechanically: run 3's failure shape is unrepresentable. Three
`chk_*` constraints exist and are validated on both the live and a fresh DB; `owner_reviewed` is
gone from the enum, the CHECK and every test.

**Risk / rollback** — 003 runs before the Task 5 pass on someone else's clone and mass-closes
rows with a generic reason. That is the DESIGNED fallback (better than an abort), and the rows
stay queryable. Rollback on the live DB: restore `others/f5a-resort/before.sql`.

---

### Task 7 — Journal lanes, the friction counter, and promotion `[P]`

**Files** — `tooling/selfheal/journal.py`, `tooling/selfheal/store.py`,
`tests/tooling/selfheal/test_journal.py`, `tests/tooling/selfheal/test_store.py`

**Interfaces**
```python
# journal.py — pure, unit-testable; no clock of its own.
FRICTION_WINDOW_DAYS = 60
PROMOTION_HITS = 3

@dataclass(frozen=True, slots=True)
class FrictionMerge:
    """The meta a friction hit produces, plus whether it counted."""

    meta: dict[str, object]
    counted: bool          # False when today already has a hit
    hits: int

def merge_friction_hit(
    meta: Mapping[str, object], *, today: date, evidence: str
) -> FrictionMerge: ...

# store.py
async def bump_friction_hit(
    self, *, artifact_id: int, repair_class: str, today: date, evidence: str,
    window_days: int = FRICTION_WINDOW_DAYS,
) -> tuple[int, int] | None:      # (repair_id, hits) or None when no row matched
```
- `merge_friction_hit` counts a hit only when `today.isoformat()` is absent from
  `meta["hit_days"]` (a list of ISO dates), appends `{date, evidence}` to `meta["evidence_log"]`
  ALWAYS (full text kept — a conflated row must be visible and splittable, design §2.2), and
  sets `meta["hits"] = len(hit_days)`.
- `bump_friction_hit` selects the newest `proposal` row with that `(artifact_id, repair_class)`
  and `found_at > now() - window`, `FOR UPDATE` (C7), merges, writes back. Returns None when
  there is no such row (caller then inserts a fresh proposal with `hits=1`).
- CLI gains `--action`, `--probe`, `--open`. `--open` requires all three of action/probe/artifact
  (argparse-level check → `parser.error(...)`, exit 2) and inserts `status=OPEN`.
- After a bump that lands the 3rd distinct day, if the row is equipped
  (`action` and `probe` and `artifact_id` all present) → `store.equip_repair` promotes it;
  otherwise log `friction_ripe_unequipped` and leave it (the report lists it).

**TDD steps**
1. `tests/tooling/selfheal/test_journal.py` — write first, run → FAIL (ImportError):
   - `test_merge_friction_hit_counts_one_hit_per_calendar_day` (same day twice → hits 1,
     evidence_log 2 entries)
   - `test_merge_friction_hit_counts_distinct_days` (three different days → hits 3)
   - `test_open_lane_requires_action_probe_and_artifact` (argparse `SystemExit`)
   - `test_open_lane_builds_an_open_seed` (`build_seed(..., open_lane=True)` → status OPEN,
     action + probe present)
2. Implement `merge_friction_hit` + the CLI flags → PASS.
3. `tests/tooling/selfheal/test_store.py` — `test_bump_friction_hit_increments_within_the_window`
   and `test_bump_friction_hit_ignores_a_row_older_than_the_window` → FAIL, then implement → PASS.
4. Property test in `tests/tooling/selfheal/test_journal.py`:
   `@given(days=st.lists(st.dates(...)))` → `hits == len(set(days))` for any hit sequence.
5. Add a promotion test: a proposal at 2 hits, equipped, third distinct day → status `open`.
6. `uv run pytest tests/ -q` → green.
7. Commit: `f5a(T7): journal lanes — unambiguous straight to open, friction counts distinct days`.

**Definition of Done** — `uv run python -m tooling.selfheal.journal --help` lists `--action`,
`--probe`, `--open`; three distinct-day hits on one `(artifact, class)` promote an equipped row
to `open`; two hits on the SAME day count once.

**Risk / rollback** — over-grouping (two real defects merged into one row) is the "more sinister"
failure (design §2.2). Mitigation: identity is EXACT `(artifact_id, repair_class)` — no fuzzy
matching — and `evidence_log` keeps every phrasing so a conflated row is splittable.

---

### Task 8 — Asymmetric expiry drains in `retro.py` `[P]`

**Files** — `tooling/selfheal/retro.py`, `tooling/selfheal/engine/conductor.py` (one call),
`tests/tooling/selfheal/test_retro.py`

**Interface**
```python
IDLE_PROPOSAL_DAYS = 90
UNCLAIMED_WAITING_DAYS = 90

@dataclass(frozen=True, slots=True)
class ExpirySummary:
    obsoleted: int
    rejected: int

async def expire_stale_rows(
    pool: asyncpg.Pool, store: SelfhealStore, *, now: datetime
) -> ExpirySummary: ...
```
- `proposal` with no hit for 90 days (`greatest(updated_at, found_at) < now - 90d`) →
  `close_repair(label=OBSOLETE, reason=f"no recurrence in 90d; hits={n}")`.
- `waiting` unclaimed for 90 days →
  `close_repair(label=REJECTED, reason="attempts exhausted (2); unclaimed 90d — needs its own effort; re-found via checker/journal if still live")`.
- Called from `_run_workload` right after `demote_veto_patterns`, its counts logged.

**TDD steps**
1. `test_retro.py` — write first, run → FAIL (ImportError):
   `test_idle_proposal_is_closed_obsolete` · `test_fresh_proposal_survives` ·
   `test_unclaimed_waiting_is_closed_rejected` · `test_recently_touched_waiting_survives`.
   Each seeds a row with an explicit `updated_at` and calls `expire_stale_rows(now=<frozen>)`.
2. Implement → PASS. 3. `uv run pytest tests/ -q` → green.
4. Commit: `f5a(T8): the parking lots drain — idle proposals and unclaimed waiting rows close`.

**Definition of Done** — nothing parks forever; every auto-close states its reason; the
conductor logs `retro_expiry_completed` with both counts.

**Risk / rollback** — a still-live finding auto-closes. Mitigation: the checker/journal re-find
it (recurrence lane, N=1) and the report lists every close.

---

### Task 9 — Per-kind doors, mechanical

**Files** — `tooling/selfheal/engine/interlocks.py`, `tooling/selfheal/engine/repair_queue.py`,
`tooling/selfheal/engine/conductor.py`, `tooling/selfheal/seed_estate.py` (state seed),
`tests/tooling/selfheal/engine/test_interlocks.py`,
`tests/tooling/selfheal/engine/test_repair_queue.py`,
`tests/tooling/selfheal/engine/test_properties.py`, `tests/test_selfheal_guards.py`

**Interfaces**
```python
# interlocks.py
DOOR_KEYS: tuple[str, ...] = (
    "door_brain", "door_claude_md", "door_rule", "door_skill",
    "door_command", "door_hook", "door_package", "door_memory",
)
DEFAULT_DOORS: dict[str, str] = {          # seeded once; owner edits by hand
    "door_brain": "closed", "door_memory": "closed",
    "door_claude_md": "open", "door_rule": "open", "door_skill": "open",
    "door_command": "open", "door_hook": "open", "door_package": "open",
}

def door_key_for(kind: str | None, world: str | None) -> str | None: ...  # C3
async def load_door_map(store: SelfhealStore) -> dict[str, str]: ...      # fail-closed

# repair_queue.py
SkipReason = Literal[
    "no_artifact", "unparseable_probe", "door_closed", "no_battery"
]

@dataclass(frozen=True, slots=True)
class SkippedRepair:
    repair: QueuedRepair
    reason: SkipReason

@dataclass(frozen=True, slots=True)
class QueuedRepair:      # gains three fields
    ...
    kind: str | None
    world: str | None
    has_battery: bool

def split_ready(
    repairs: tuple[QueuedRepair, ...], *, doors: Mapping[str, str]
) -> tuple[tuple[QueuedRepair, ...], tuple[SkippedRepair, ...]]: ...
```
- `_FETCH_OPEN` gains `a.kind, a.world, a.has_battery` to the SELECT list.
- Launchable ⇐ artifact present ∧ probe parseable ∧ `doors[door_key_for(kind, world)] == "open"`
  ∧ (`kind != "hook"` ∨ `has_battery`). An unknown/missing door key reads as CLOSED (fail-closed).
- The GLOBAL `doors` breaker is unchanged and still gates the whole loop before this
  (`conductor.py:441-444`) — per-kind doors are an ADDITIONAL, narrower gate, never a bypass.
- `_run_repair_loop` logs one line per reason and merges the counts into run meta:
  `{"skipped_no_artifact": n, "skipped_unparseable_probe": n, "skipped_door_closed": n,
  "skipped_no_battery": n}`.
- `seed_estate.seed_estate` seeds the eight state rows when absent (never overwriting an
  existing value — the same reasoning that keeps it off the `doors` breaker,
  `seed_estate.py:180-185`).

**TDD steps**
1. RED, proven this session (RED probe 6): today a hook row with `has_battery=False` is
   launchable (`ready=1 skipped=0`) and `split_ready` takes no door argument
   (`co_varnames[:2] == ('repairs', 'ready')`). Write the failing tests:
   - `test_repair_queue.py::test_hook_without_a_battery_is_skipped` (reason `no_battery`)
   - `::test_closed_kind_door_skips_the_row` (reason `door_closed`)
   - `::test_prod_world_uses_the_brain_door` (a `world='prod'` rule row is skipped while
     `door_rule` is open and `door_brain` closed)
   - `test_interlocks.py::test_door_key_for_maps_kind_and_world` (parametrized, all 8 keys)
   - `::test_missing_door_key_reads_as_closed`
   Run → FAIL.
2. Implement; update `_run_repair_loop`, the property test
   `test_split_ready_is_an_exact_partition` (pass an all-open door map, assert the partition
   still covers every id and that `skipped` now carries reasons), and every `split_ready(` /
   `QueuedRepair(` construction in tests.
3. The doors-table ↔ `DOOR_KEYS` drift-lock is NOT written here — it belongs with the table it
   parses, so **Task 20 owns it** (writing it earlier would need a strict-xfail for no gain).
4. `uv run pytest tests/ -q` → green.
5. Commit: `f5a(T9): the doors become per-kind and mechanical`.

**Definition of Done** — a hook row with no battery, and any prod-world row, are skipped with a
NAMED reason that appears in run meta; `door_key_for` covers all 8 keys; the global breaker still
short-circuits everything.

**Risk / rollback** — a mis-mapped key silently opens the prod bundle. Mitigation: the
parametrized `door_key_for` test enumerates every (kind, world) pair the estate actually seeds.

---

### Task 10 — Battery manifest + `engine/batteries.py` + `has_battery` from the manifest

**Files** — NEW `tooling/selfheal/batteries/manifest.json` · NEW
`tooling/selfheal/engine/batteries.py` · EDIT `tooling/selfheal/seed_estate.py` (kill `_BATTERY`)
· NEW `tests/tooling/selfheal/engine/test_batteries.py` · EDIT
`tests/tooling/selfheal/test_seed_estate.py` · NEW drift-lock in `tests/test_selfheal_guards.py`

**The manifest (shape; entries completed in Tasks 11–12)**
```json
{
  "version": 1,
  "batteries": {
    ".claude/hooks/rules-gate.sh":
      {"battery": "battery-c.sh", "scenarios": 12},
    ".claude/hooks/selfheal-write-gate.sh":
      {"battery": "battery-c.sh", "scenarios": 8},
    ".claude/hooks/config-change-watchman.sh":
      {"battery": "battery-c.sh", "scenarios": 3},
    ".claude/hooks/require-harden-marker.sh":
      {"battery": "battery-c.sh", "scenarios": 2},
    ".claude/hooks/dev-ledger-gate.sh":
      {"battery": "battery-c.sh", "scenarios": 8},
    ".claude/hooks/commit-ledger-gate.sh":
      {"battery": "battery-c.sh", "scenarios": 1},
    ".claude/hooks/session-start.sh":
      {"battery": "battery-c.sh", "scenarios": 3},
    ".claude/hooks/lib-config-sha.sh":
      {"battery": "battery-b.sh", "scenarios": 2},
    ".claude/hooks/lib-git-classify.sh":
      {"battery": "battery-c.sh", "scenarios": 2},
    ".claude/hooks/pre_compact_snapshot.sh":
      {"battery": "battery-compaction.sh", "scenarios": 3},
    ".claude/hooks/session_start_compact_restore.sh":
      {"battery": "battery-compaction.sh", "scenarios": 2}
  },
  "uncovered": []
}
```
**Interface**
```python
# tooling/selfheal/engine/batteries.py
MANIFEST_PATH = Path("tooling/selfheal/batteries/manifest.json")
BATTERY_TIMEOUT_S = 600
BatteryStatus = Literal["green", "red", "error"]

@dataclass(frozen=True, slots=True)
class BatteryEntry:
    hook_path: str
    battery: str          # a file name inside tooling/selfheal/batteries/
    scenarios: int

@dataclass(frozen=True, slots=True)
class BatteryResult:
    status: BatteryStatus
    exit_code: int | None
    output: str           # last 4000 chars, for the row and the log

def load_manifest(repo_root: Path) -> dict[str, BatteryEntry]: ...
def battery_for_hook(manifest: Mapping[str, BatteryEntry],
                     artifact_path: str) -> BatteryEntry | None: ...
def run_battery(*, repo_root: Path, entry: BatteryEntry,
                hooks_dir: Path) -> BatteryResult: ...
```
`run_battery` runs `bash <repo_root>/tooling/selfheal/batteries/<entry.battery>` with
`cwd=repo_root` (MASTER's copy — the judge is never the fixer's, design §4.6) and
`env |= {"HOOKS_DIR": str(hooks_dir)}`. exit 0 → green · exit 1 → red · **anything else, a
`subprocess.TimeoutExpired`, or a missing file → error** ("couldn't check" is never a pass and
never a culprit). Catches: `subprocess.TimeoutExpired` and `OSError` only.

`seed_estate`: delete `_BATTERY`; `has_battery=hook.relative_to(repo_root).as_posix() in
load_manifest(repo_root)`.

**TDD steps**
1. `tests/tooling/selfheal/engine/test_batteries.py` first → FAIL (ImportError):
   - `test_load_manifest_reads_every_entry` (count matches the file)
   - `test_battery_for_hook_returns_none_for_an_unlisted_path`
   - `test_run_battery_green_on_exit_zero` / `_red_on_exit_one` /
     `_error_on_any_other_exit` / `_error_on_a_missing_file` / `_error_on_timeout`
     (each with a 3-line stub script in `tmp_path` and a monkeypatched
     `BATTERY_TIMEOUT_S = 1` for the timeout case)
   - `test_run_battery_passes_hooks_dir_through` (a stub battery that echoes `$HOOKS_DIR`)
2. Implement → PASS.
3. `tests/tooling/selfheal/test_seed_estate.py`: change line 86 to
   `assert by_path[".claude/hooks/session-start.sh"].has_battery is True` and add
   `assert by_path[".claude/hooks/rules-gate.sh"].has_battery is True` (the corrupt-registry fix,
   design E9). Run → FAIL, then implement the `seed_estate` change → PASS.
4. Drift-lock in `tests/test_selfheal_guards.py` (no xfail — the allowlist carries the gap):
   ```python
   def test_every_wired_hook_has_a_battery_or_is_allowlisted() -> None:
       """Coverage universe = wired(settings.json) ∪ delegated(called by a hook).
       Same two-part definition as tests/test_hook_wiring_drift.py."""
   ```
   It reuses `_registered_hook_names()` (import it from `tests.test_hook_wiring_drift`), adds
   every `.sh` referenced by another hook file, then asserts
   `universe ⊆ manifest.batteries ∪ manifest.uncovered`. Ship it GREEN by listing the 10
   still-uncovered wired hooks in `manifest.uncovered`
   (`skill-eval.sh` · `block-git-push.sh` · `block-dangerous-git.sh` · `require-selfverify.sh` ·
   `block-commit-on-reviewer-worktrees.sh` · `require-selfcheck-stamp.sh` ·
   `checkout-claim-guard.sh` · `require-agent-model-tag.sh` ·
   `checkout-claim-session-start.sh` · `checkout-claim-session-end.sh`) plus
   `lib-checkout-claim.sh`. Tasks 11–12 empty that list; Task 12 adds the shrink-only ratchet
   `assert manifest["uncovered"] == []`.
5. `uv run pytest tests/ -q` → green.
6. Commit: `f5a(T10): the battery manifest is the coverage ground truth`.

**Definition of Done** — `has_battery` comes from the manifest, not a hand-typed frozenset;
`run_battery` distinguishes green / red / error; the coverage drift-lock exists and names the 10
gaps.

**Risk / rollback** — a manifest typo silently marks a hook uncovered → its door shuts (fail-closed,
the intended direction). The drift-lock catches an unlisted wired hook.

---

### Task 11 — `battery-checkout-claim.sh` (the 9 scenarios, re-authored) `[P]`

**Context:** the 9 scenarios exist ONLY as prose in the 2026-07-28 session record — nothing to
copy from disk (hand-off gotcha). Re-author them.

**Files** — NEW `tooling/selfheal/batteries/battery-checkout-claim.sh` · EDIT
`tooling/selfheal/batteries/manifest.json` (4 entries: `checkout-claim-guard.sh`,
`checkout-claim-session-start.sh`, `checkout-claim-session-end.sh`, `lib-checkout-claim.sh`)

**House standard (copy battery-c's shape):** `set -uo pipefail`; `HOOKS_DIR="${HOOKS_DIR:-$root/.claude/hooks}"`;
a `check()` helper printing one `PASS`/`FAIL` line per scenario; a `mktemp -d` sandbox with a
`trap` cleanup; fake stdin JSON; `exit 1` on any FAIL, `exit 0` on all-pass.

**The 9 scenarios**
1. no claim exists → `claim_state` echoes `none`; a write is allowed (exit 0).
2. this session claims, then writes again → `mine`; allowed.
3. a live FOREIGN pid holds the claim → `foreign-live`; in enforce mode the write is BLOCKED
   (exit 2) and the message routes to EnterWorktree.
4. the claiming pid is dead → `stale`; the write is allowed and the claim is taken over.
5. the claim is older than the TTL → `stale`, same as 4.
6. `CHECKOUT_CLAIM_MODE=advisory` (set in the hook's own env) → a foreign-live write WARNS and
   is allowed (exit 0).
7. **env immunity:** `CHECKOUT_CLAIM_MODE=advisory` set INSIDE a Bash tool payload does NOT
   reach the hook — a foreign-live write is still blocked. (This refuted an asserted hole on
   2026-07-28; keep the scenario as the proof.)
8. a read-only session (SessionStart with no write) never creates a claim.
9. SessionEnd releases the claim → the next `claim_state` echoes `none`.

**Fixture rule (the lesson that cost a false failure):** the sandbox repo must NOT live under
`/tmp` — that is one of the gate's own scratch exemptions and every scenario reports a false
PASS/FAIL there. ~~Create the fixture repos under `"$root/others/battery-fixtures-$$"`~~
**AMENDED at Execute 2026-07-28 — `others/` is WRONG for the same reason.** The guard's
exemption list is `/tmp/*|*/others/*|*/.claude/worktrees/*`
(`checkout-claim-guard.sh:25-27`), so a fixture under `others/` is exempt too and 7 of the 9
scenarios reported a false FAIL on the first run (the guard exits 0 before ever reading the
claim). Fixtures go under **`/var/tmp/battery-checkout-claim-$$`** — matched by NO exemption
glob, outside git, removed by the `trap`. The generalized lesson, now written into the battery
itself: a path-scoped gate's fixture must live where the gate actually LOOKS, and scenario 1
proves it by asserting the claim file was really created — which is what caught this.

**TDD steps**
1. Write the battery; run `bash tooling/selfheal/batteries/battery-checkout-claim.sh` against the
   INSTALLED hooks → expect `battery-checkout-claim: ALL PASS`, exit 0.
2. Prove it BITES (non-vacuity): copy the hooks to a sandbox dir, break
   `lib-checkout-claim.sh` (flip the default back to `advisory`), run with
   `HOOKS_DIR=<sandbox>` → expect scenario 3 to FAIL and exit 1. Record both outputs in the
   commit body.
3. Add the 4 manifest entries; `uv run pytest tests/tooling/selfheal/engine/test_batteries.py -q`
   → PASS.
4. Drop those four names from `manifest.uncovered` in the same commit; `uv run pytest tests/ -q`
   → green (the coverage lock now has 7 names left on the allowlist).
5. Commit: `f5a(T11): the checkout-claim gate finally has its battery (9 scenarios)`.

**Definition of Done** — 9 PASS lines against the installed hooks; a deliberately broken hook
makes it exit 1; the manifest lists all four files.

**Risk / rollback** — a scenario that depends on real pids is flaky. Mitigation: use a
deliberately-dead pid (`$$` of a subshell that has exited) rather than sleeping.

---

### Task 12 — The three remaining batteries + `HOOKS_DIR` for battery-b / battery-compaction `[P]`

**Files** — NEW `tooling/selfheal/batteries/battery-git-guards.sh` (block-git-push ·
block-dangerous-git · block-commit-on-reviewer-worktrees) · NEW
`tooling/selfheal/batteries/battery-gates.sh` (require-selfverify · require-selfcheck-stamp ·
require-agent-model-tag) · NEW `tooling/selfheal/batteries/battery-info.sh` (skill-eval smoke) ·
EDIT `tooling/selfheal/batteries/battery-b.sh` + `battery-compaction.sh` (parameterize) ·
EDIT `tooling/selfheal/batteries/battery-c.sh` (one leftover) · EDIT `manifest.json`

**Scenario floor per hook** (each needs at least a block case, a pass case, and a fail-closed case):
- `block-git-push.sh`: a `git push` is blocked (exit 2) · `git status` passes · a quoted mention
  (`echo "git push"`) passes.
- `block-dangerous-git.sh`: `git reset --hard` blocked · `git checkout -- .` blocked ·
  `git log` passes.
- `block-commit-on-reviewer-worktrees.sh`: a commit from a reviewer worktree path blocked · from
  the main checkout allowed.
- `require-selfverify.sh`: a staged plan doc with an unchecked `- [ ]` blocked · complete block
  with all eight gates passes · a combined `git add && git commit` with a dirty plan blocked.
- `require-selfcheck-stamp.sh` / `require-agent-model-tag.sh`: one block + one pass each.
- `skill-eval.sh`: exits 0 and emits its prompt block (smoke only).

**Parameterization** — replace `$root/.claude/hooks/` with `$HOOKS_DIR/` everywhere in
`battery-b.sh` (lines 25, 31, 45, 46, 71, 86, 104, 105, 106) and `battery-compaction.sh`
(lines 10, 11), adding `HOOKS_DIR="${HOOKS_DIR:-$root/.claude/hooks}"` after the `root=` line in
both. In `battery-c.sh` fix the ONE leftover at line 276
(`cp "$root/.claude/hooks/lib-config-sha.sh"` → `cp "$HOOKS_DIR/lib-config-sha.sh"`) so the
battery really judges the hooks under test. Leave `battery-b.sh:85`'s `git -C "$root" show
'672250ba^:…'` alone — that is a HISTORY read, not a hook read.

**TDD steps**
1. Write each battery; run each against the installed hooks → `ALL PASS`, exit 0.
2. Non-vacuity for each: point `HOOKS_DIR` at a sandbox copy with the guard neutered
   (`exit 0` at the top) → the battery exits 1. Record the pair per battery.
3. Re-run the parameterized batteries BOTH ways:
   `bash tooling/selfheal/batteries/battery-b.sh` and
   `HOOKS_DIR=.claude/hooks bash tooling/selfheal/batteries/battery-b.sh` → identical output.
4. Fill the manifest for the remaining seven names, empty `uncovered` to `[]`, and ADD the
   shrink-only ratchet line to `test_every_wired_hook_has_a_battery_or_is_allowlisted`:
   `assert manifest["uncovered"] == [], "every wired hook now has a battery — the allowlist is shrink-only"`.
   Run → PASS (and it can never grow again).
5. `uv run pytest tests/ -q` → green.
6. Commit: `f5a(T12): every wired hook has a battery; b and compaction take HOOKS_DIR`.

**Definition of Done** — 18 wired hooks + 3 libs + commit-ledger-gate all appear in the manifest;
`uncovered == []`; the coverage drift-lock passes unmarked; all five batteries run green against
the installed set and red against a neutered one.

**Risk / rollback** — a battery that never bites is worse than none. Mitigation: step 2's
non-vacuity proof is mandatory per battery and its output goes in the commit body.

---

### Task 13 — Merge-time diff-scope validation (ALL repairs) `[P]`

**Files** — `tooling/selfheal/engine/worktrees.py`,
`tests/tooling/selfheal/engine/test_worktrees.py`

**Interface**
```python
def validate_diff_scope(
    repo_root: Path, branch: str, declared_path: str
) -> tuple[str, ...]:
    """Paths in `master..branch` outside {declared_path, tests/**}; empty = OK."""
```
Wired INSIDE `cherry_pick_into_master` before the pick (the landing choke point that already
refuses on a dirty declared path). A non-empty result → log `diff_scope_rejected` with the
offending paths and return `None` (the existing "must not be landed" signal — the conductor
already treats `None` as a refused merge, `conductor.py:801-803`).

**TDD steps**
1. `test_worktrees.py` — write first → FAIL (ImportError):
   - `test_diff_scope_accepts_the_declared_file_and_tests`
   - `test_diff_scope_accepts_a_file_under_a_declared_directory`
   - `test_diff_scope_rejects_an_unrelated_file`
   - `test_cherry_pick_refuses_a_branch_that_touched_settings` (build a real tiny repo in
     `tmp_path`, commit `.claude/settings.json` on the branch, assert the return is `None` and
     master's HEAD did not move)
2. Implement → PASS.
3. Property test in `tests/tooling/selfheal/engine/test_properties.py`:
   for any path list, `validate_diff_scope`'s output ⊆ the input and contains no path that
   equals the declared path, is under it, or starts with `tests/`.
4. `uv run pytest tests/ -q` → green. 5. Commit:
   `f5a(T13): nothing outside the declared path and tests/ can ever land`.

**Definition of Done** — a fixer that wrote outside its lease (via a bash redirect, past a
neutered in-worktree gate — design G3) cannot land it; the refusal is logged with the paths.

**Risk / rollback** — a legitimate multi-file repair is refused. That is the intended shape: a
wider fix belongs in a NEW repair row with its own declared path (the write-gate says exactly
this at `selfheal-write-gate.sh:41-43`).

---

### Task 14 — The conductor's battery leg (pre-merge, master-owned, dual rerun) + per-kind deny rules

**Files** — `tooling/selfheal/engine/conductor.py`, `tooling/selfheal/engine/batteries.py`,
`tooling/selfheal/engine/launchers.py`, `tests/tooling/selfheal/engine/test_conductor.py`,
`tests/tooling/selfheal/engine/test_launchers.py`,
`tests/tooling/selfheal/engine/test_batteries.py`

**Interfaces**
```python
# batteries.py — the LUCI-style protocol, pure of the conductor's plumbing.
BatteryVerdict = Literal["green", "battery_red", "battery_infra_red", "battery_error"]

def judge_hook_change(
    *, repo_root: Path, entry: BatteryEntry, worktree: Path
) -> tuple[BatteryVerdict, str]:
    """worktree-red -> rerun on MASTER's hooks -> retry worktree once."""

# launchers.py
def deny_rules_for(kind: str | None) -> tuple[str, ...]:
    """settings is ALWAYS denied; the hooks deny lifts only for kind='hook'."""
```
`judge_hook_change` sequence (design §4.6):
1. `run_battery(hooks_dir=worktree/".claude/hooks")` → green ⇒ `("green", output)`.
2. red ⇒ `run_battery(hooks_dir=repo_root/".claude/hooks")`; master red too ⇒
   `("battery_infra_red", …)` (pre-existing corruption or a broken battery — the fix is NOT
   blamed).
3. master green ⇒ retry the worktree battery ONCE; still red ⇒ `("battery_red", …)`.
4. any `error` status at any step ⇒ retry that step once, then `("battery_error", …)`.

Wired in `_attempt_repair` after the fixer commits and BEFORE `_verify_and_land`, for
`repair.kind == "hook"` only:
- green → proceed to the verifier;
- anything else → record the attempt as `status="open"`, `verdict="red"`,
  `meta.battery_verdict=<verdict>`, log `battery_completed` with the verdict, return False
  (a failed attempt; nothing was merged, so there is nothing to revert);
- `battery_infra_red` ALSO auto-opens a finding through the store:
  `RepairSeed(seed_key=f"battery-infra-{entry.hook_path}-{run_id}", found_by=CHECKER,
  repair_class="battery_infra_red", status=OPEN, artifact_path=entry.hook_path,
  probe=f"cmd: bash tooling/selfheal/batteries/{entry.battery}",
  action="The battery is red against MASTER's own hooks — repair the hook or the battery.")`.

`deny_rules_for`: `("Edit(.claude/settings*)",)` for `kind == "hook"`,
`("Edit(.claude/settings*)", "Edit(.claude/hooks/**)")` otherwise. `build_fixer_launch` calls it
with `repair.kind`. Also re-stamp the module docstring's CLI version line to
**2.1.220 (verified 2026-07-28)**.

**TDD steps**
1. `test_batteries.py` — write first → FAIL:
   `test_judge_returns_green_when_the_worktree_battery_passes` ·
   `test_master_red_reports_infra_not_culprit` · `test_flake_is_filtered_by_the_retry` ·
   `test_persistent_worktree_red_blames_the_fix` · `test_error_never_reads_as_pass_or_culprit`.
   Drive them with a stub battery script whose exit code is read from a counter file, so
   "red then green" and "red twice" are both expressible.
2. Implement `judge_hook_change` → PASS.
3. `test_launchers.py`: `test_hook_repair_may_edit_hooks_but_never_settings` and
   `test_non_hook_repair_keeps_the_blanket_hooks_deny` → FAIL, implement → PASS.
4. `test_conductor.py`: `test_a_red_battery_blocks_the_merge` — seed a `kind='hook'` repair, make
   the shim commit, point the manifest at a stub battery that fails, assert the row is `open`
   with `meta.battery_verdict == 'battery_red'` and master's HEAD did not move.
5. `uv run pytest tests/ -q` → green. 6. Commit:
   `f5a(T14): a hook fix is judged by master's battery, never by its own`.

**Definition of Done** — the fixer's worktree copy of a battery cannot influence the verdict;
one red never acts alone; "couldn't run" is its own verdict.

**Risk / rollback** — a flaky battery still ejects a good fix (design G1). Mitigations: the
dual rerun + retry-once, hermetic sandboxes, and every auto-action logged AND reported.

---

### Task 15 — Post-merge belt: re-run, auto-revert, re-stamp the config manifest

**Files** — `tooling/selfheal/engine/conductor.py`, `tooling/selfheal/engine/worktrees.py`,
`tests/tooling/selfheal/engine/test_conductor.py`,
`tests/tooling/selfheal/engine/test_worktrees.py`

**Interfaces**
```python
# worktrees.py
def revert_commit(repo_root: Path, sha: str) -> bool: ...
def restamp_config_manifest(repo_root: Path, repair_id: int) -> str | None:
    """Re-run lib-config-sha.sh into .claude/approved-config.sha256 and commit
    it. Returns the commit sha, or None when the manifest was already current."""
```
After a successful `cherry_pick_into_master` of a `kind='hook'` repair:
1. `run_battery(hooks_dir=repo_root/".claude/hooks")` — the INSTALLED set this time.
2. red or error → `revert_commit` + `record_attempt_result(status="reverted")` +
   `merge_repair_meta(repair_id, {"revert_reason": "battery_red" | "battery_error"})` +
   `logger.warning("repair_reverted_post_merge", …)`. No re-stamp (the bytes are back).
3. green → `restamp_config_manifest` (C2b) and log `config_manifest_restamped`.
`revert_reason` values stay DISTINCT from an owner veto so the breaker analytics never conflate
them (design §4.6).

**TDD steps**
1. `test_worktrees.py`: `test_restamp_writes_the_current_sha_and_commits` (a tmp repo carrying
   `lib-config-sha.sh` + a stale manifest; assert the file now equals the lib's output and one
   commit was made) · `test_restamp_is_a_no_op_when_already_current` (returns None, no commit) ·
   `test_revert_commit_undoes_the_landed_change`. Write → FAIL → implement → PASS.
2. `test_conductor.py::test_a_post_merge_red_battery_reverts_and_records_why` — land a hook
   repair with a stub battery that passes pre-merge and fails post-merge; assert the row is
   `reverted` with `meta.revert_reason == 'battery_red'` and master's HEAD is back.
3. `test_conductor.py::test_a_landed_hook_repair_restamps_the_config_manifest`.
4. `uv run pytest tests/ -q` → green. 5. Commit:
   `f5a(T15): a red battery after landing reverts itself; a green one re-stamps the manifest`.

**Definition of Done** — S2 holds: a hook defect is repaired the same night, battery-gated, zero
owner clicks; a red battery auto-reverts and the row records why; the sha lock never goes stale
behind the machine.

**Risk / rollback** — the re-stamp could hide an unapproved settings change. It cannot:
`settings.json` is not an artifact kind, so no repair can declare it, and Task 13's diff-scope
refuses to land anything outside `{declared, tests/**}`.

---

### Task 16 — Trial mode (D27.2, implemented) `[P]`

**Files** — `tooling/selfheal/engine/worktrees.py`, `tooling/selfheal/engine/conductor.py`,
`tooling/selfheal/seed_estate.py` (seed `trial_runs_left=2`),
`tests/tooling/selfheal/engine/test_worktrees.py`,
`tests/tooling/selfheal/engine/test_conductor.py`

**Interfaces**
```python
# worktrees.py
def branch_for_trial(run_id: int) -> str:            # "selfheal/trial-run-<id>"
def create_trial_worktree(repo_root: Path, *, run_id: int) -> Path: ...
def remove_trial_worktree(repo_root: Path, worktree: Path) -> None:
    """Removes the WORKTREE and keeps the BRANCH — the report names it."""
def cherry_pick_into(
    target_root: Path, shas: tuple[str, ...], declared_path: str,
    *, source_root: Path | None = None
) -> str | None: ...
```
`cherry_pick_into_master` becomes a thin alias of `cherry_pick_into(repo_root, …)` so no call
site changes meaning. `validate_diff_scope` (T13) runs for BOTH targets.

Conductor: read `state.trial_runs_left` at run start; while `> 0`, create the trial worktree from
CURRENT master (never reuse a week-old branch — design G7) and land every green repair there;
at run end decrement **only when `tally.planned > 0`**; at close-out remove the worktree, keep
the branch. Run meta gains `{"trial": True, "trial_branch": branch}`.

**TDD steps**
1. `test_worktrees.py`: `test_trial_branch_is_named_for_the_run` ·
   `test_trial_worktree_removal_keeps_the_branch` (assert `git branch --list` still shows it).
   Write → FAIL → implement → PASS.
2. `test_conductor.py::test_trial_run_lands_on_the_trial_branch_not_master` — `trial_runs_left=2`,
   one green repair; assert master's HEAD is unchanged, the trial branch is one commit ahead, the
   counter is 1, and run meta names the branch.
3. `test_conductor.py::test_trial_counter_does_not_decrement_on_an_empty_run` (planned 0).
4. `test_conductor.py::test_zero_trial_runs_left_lands_on_master` (the existing green-repair test
   must keep passing with the counter at 0 — assert it explicitly).
5. `uv run pytest tests/ -q` → green. 6. Commit: `f5a(T16): the first two runs land on a trial branch`.

**Definition of Done** — with `trial_runs_left > 0` master never moves; the branch survives for
review; the owner's "ok" (a `set_state` with reason + who) sets the counter to 0 and normal
landing resumes.

**Risk / rollback** — a conflict on the trial branch. It is a failed attempt, honestly counted;
the branch is disposable (`git branch -D`).

---

### Task 17 — Saturday battery sweep + the checker's unreported-run finding

**Files** — `tooling/selfheal/engine/conductor.py`, `tooling/selfheal/engine/batteries.py`,
`tooling/selfheal/checker.py`, `tests/tooling/selfheal/engine/test_batteries.py`,
`tests/tooling/selfheal/test_checker.py`, `tests/tooling/selfheal/engine/test_conductor.py`

**Interfaces**
```python
# batteries.py
async def sweep_all_batteries(
    store: SelfhealStore, *, repo_root: Path, run_id: int
) -> tuple[int, int]:      # (run, findings_opened)

# checker.py
async def find_unreported_runs(
    pool: asyncpg.Pool, store: SelfhealStore, *, run_id: int, now: datetime,
    days: int = 7,
) -> int:                  # findings opened
```
`_Tally` gains `sweep_findings: int = 0`, set from `sweep_all_batteries`' second return value —
Task 18's report flag reads it.
- The sweep runs EVERY distinct battery in the manifest against the INSTALLED hooks, once
  (deduplicate by battery file name — battery-c covers 7 hooks), deterministic and tokenless.
  A red or error opens ONE `open` row per battery with a prefilled action and a `cmd:` probe.
  Placed in `_run_workload` right after `run_checker`, before the miner.
- `find_unreported_runs`: any `runs` row `finished_at < now - 7d` with no `report_shown` metric
  carrying `meta.run_id = <id>` → an `open` finding, artifact
  `.claude/rules/selfheal.md`, action `"Render the pending report for run N per selfheal.md §Report."`,
  probe `"cmd: psql -d selfheal -tAc \"SELECT count(*) FROM metrics WHERE name='report_shown' AND meta->>'run_id'='N'\" | grep -qx 1"`.
  Called at the end of `run_checker`.

**TDD steps**
1. `test_batteries.py::test_sweep_opens_a_finding_for_a_red_battery` and
   `::test_sweep_runs_each_battery_file_once` (a manifest with three hooks sharing one battery →
   one invocation). Write → FAIL → implement → PASS.
2. `test_checker.py::test_a_run_unreported_for_seven_days_becomes_a_finding` and
   `::test_a_reported_run_produces_no_finding`. Write → FAIL → implement → PASS.
3. `test_conductor.py::test_the_saturday_bundle_runs_the_battery_sweep` (extend the existing
   `test_full_saturday_bundle_runs_with_doors_closed`).
4. `uv run pytest tests/ -q` → green. 5. Commit:
   `f5a(T17): the batteries run weekly, and a skipped report becomes a repair`.

**Definition of Done** — silent hook corruption (design E11 / repair 119) is caught within 7
days; a report nobody renders re-escalates itself into the queue (S4).

**Risk / rollback** — the sweep adds wall-clock to every run. Measure it in step 3 and record the
number; the batteries are seconds-scale bash, well inside the 3 h budget.

---

### Task 18 — The report: run flag · session-start line · rule §Report · battery updates

**Files** — `tooling/selfheal/store.py` (`RunResult.report_pending`),
`tooling/selfheal/engine/conductor.py`, **`.claude/hooks/session-start.sh` (a HOOK edit —
authorized by the owner's approval of this design; hand-off LOCKED decisions)**,
`tooling/selfheal/batteries/battery-b.sh` §2, `tooling/selfheal/batteries/battery-c.sh` §23/§24,
`.claude/approved-config.sha256`, `.claude/rules/selfheal.md`,
`tests/tooling/selfheal/engine/test_store_engine.py`,
`tests/tooling/selfheal/engine/test_conductor.py`

**The hook's new lines** (numbers and enum values ONLY — D27.3; never DB free text):
```bash
    echo "selfheal: doors=${DOORS:-?} open=${OPEN:-0} unreported-fixed=${FIXED:-0}"
```
plus, when `state.report_pending_run` is set, one more line from ONE additional query:
```
selfheal: run <N> report pending — done <d> failed <f> reverted <r> skipped <s>
```
`d/f/r` come from `repairs WHERE run_id = N` (fixed / waiting / reverted), `s` from `runs.skipped`
(C8); `unreported-fixed` counts `status='fixed' AND meta->>'reported_at' IS NULL`.

**`.claude/rules/selfheal.md` §Report (≤8 lines, drafted here; the fresh-reader check in Task 20
may sharpen the wording, never the mechanism):**
```markdown
## The report — the owner's only channel
When the session-start line says a run's report is PENDING, render it in chat BEFORE your main
work, from one SELECT over that run's rows: repaired (id · path · one-line result) · failed ·
reverted + reason · the parked `waiting` backlog · ripe-but-unequipped observations · `others/`
deletion candidates (REPORT-ONLY — the machine never deletes there). Then call
`mark_report_shown(<run_id>)` ONCE: it stamps the rows, records the `report_shown` metric and
clears the flag in one operation — clearing IS the stamp, so "cleared but never shown" cannot
happen. A run left unreported for 7 days becomes a repair the machine queues against itself.
```

**TDD steps**
1. `test_store_engine.py::test_finish_run_raises_the_report_flag` and
   `::test_finish_run_leaves_the_flag_down_for_an_empty_run` → FAIL → add
   `RunResult.report_pending: bool = False` and the state write inside `finish_run`'s
   transaction → PASS.
2. `test_conductor.py::test_a_run_that_attempted_something_flags_a_pending_report`. The
   conductor computes the flag in its `finally` block, where the tally is final:
   `report_pending=(tally.planned + tally.skipped + tally.demoted + tally.sweep_findings) > 0`
   (`sweep_findings` is the counter Task 17 adds to `_Tally`; it starts at 0, so a run that did
   literally nothing raises no flag).
3. Edit `session-start.sh`. Prove it by hand BOTH ways:
   ```bash
   bash .claude/hooks/session-start.sh
   psql -d selfheal -c "INSERT INTO state (key, value, reason, changed_by) VALUES ('report_pending_run','3','probe','plan') ON CONFLICT (key) DO UPDATE SET value='3'"
   bash .claude/hooks/session-start.sh          # expect the extra pending line
   psql -d selfheal -c "DELETE FROM state WHERE key='report_pending_run'"
   ```
4. Update `battery-b.sh:32` and `battery-c.sh:385-401` to the new strings, and ADD one scenario
   to battery-c: with a stub psql emitting a pending row, the hook prints the pending line.
   Run both batteries → ALL PASS.
5. **Re-stamp the config manifest** (the hook changed — see §1.4):
   `bash .claude/hooks/lib-config-sha.sh > .claude/approved-config.sha256`, then
   `uv run pytest tests/test_selfheal_guards.py -q` → green.
6. Edit `.claude/rules/selfheal.md` (§Report + the session-start-line paragraph's new counter
   name). Check the cap: `wc -l < .claude/rules/selfheal.md` → **≤ 100**.
7. `uv run pytest tests/ -q` → green. 8. Commit (ONE commit carrying hook + battery + sha +
   rule): `f5a(T18): the run report reaches the owner in chat, and nags until it does`.

**Definition of Done** — after a run that did anything, the very next session's first lines carry
the pending report; rendering it is one SELECT + one store call; the sha lock is green.

**Risk / rollback** — the hook is the estate's most-loaded file; a syntax error breaks every
session start. Mitigation: batteries b + c both cover it, run BOTH before committing, and
`bash -n .claude/hooks/session-start.sh` as a syntax check.

---

### Task 19 — Retro contract rewrite (`process-retro.md` + the ingest verbs)

**Files** — `.claude/commands/process-retro.md`, `tooling/selfheal/engine/works.py`,
**`tooling/selfheal/engine/launchers.py` (`_RETRO_PROMPT` teaches the new schema — it lives
HERE, not in the command file)**, `tests/tooling/selfheal/engine/test_works.py`,
`tests/tooling/selfheal/engine/test_launchers.py`

**The new output contract** (replacing the bare-proposal array):
```json
[{"equip":   {"id": 42, "action": "...", "probe": "cmd: ..."}},
 {"cluster": {"ids": [24, 93, 161], "action": "...", "probe": "cmd: ...",
              "artifact": "tests/test_rule_guards_drift.py"}},
 {"reject":  {"id": 77, "reason": "..."}}]
```
`ingest_retro` dispatches: `equip` → `store.equip_repair` · `cluster` → one new equipped row via
`insert_repair_seed(status=OPEN)` then `close_repair(BECAME_TASK, f"clustered into repair {new}")`
for each member · `reject` → `close_repair(REJECTED, reason)`. An unknown verb or a malformed
item is WARNED and skipped (fail-closed, the `parse_json_result` precedent). The conductor stays
the only writer (C2): every text still crosses the sanitize choke point.

**`process-retro.md` edits** — remove every reference to the accumulator that does not exist
(steps 0, 2, 4, 6b, 10 mention `## Log` / `## Retro history`); input 2 becomes
"last window's applied changes, read from `metrics` + `repairs.outcome`"; step 6b's acceptance
learning reads `closed(rejected)` history; step 8's bookkeeping becomes
"close each consumed row with a label and a reason (`became_task` / `rejected` / `obsolete`) —
never a status nothing reads"; the unattended output section carries the new verb schema.
Keep the file ≤250 lines (it is 65 today).

**TDD steps**
1. `test_works.py` — write first → FAIL:
   `test_equip_verb_equips_an_existing_row` · `test_cluster_verb_opens_one_row_and_closes_members`
   · `test_reject_verb_closes_with_the_reason` · `test_unknown_verb_writes_nothing` ·
   `test_a_malformed_item_never_raises`.
2. Implement → PASS.
3. Rewrite `process-retro.md`; grep-prove the dead references are gone:
   `grep -n "Retro history\|## Log" .claude/commands/process-retro.md` → **no output**.
4. `uv run pytest tests/ -q` → green. 5. Commit:
   `f5a(T19): the retro advances or closes a row — it no longer feeds its own pile`.

**Definition of Done** — a retro output either advances a row or closes it with a reason; the
self-feeding proposal pile (design E6) ends; the command names no file that does not exist.

**Risk / rollback** — the unattended retro emits the OLD schema on its next run and writes
nothing. Acceptable and visible: `work_result_unparseable` / the ignore-warning fires, and the
prompt in `launchers.py::_RETRO_PROMPT` is updated in the same commit to teach the new schema.
**Do not forget that prompt** — it is in `launchers.py`, not in the command file.

---

### Task 20 — Prose, spec, guards + the knowledge-sync gate

**Files** — `.claude/rules/selfheal.md` (doors table) · `.claude/rules/process.md:60` ·
`CLAUDE.md:20` · `.claude/skills/harden-skill/SKILL.md:42-43` · `.../hooks.md:81` ·
`.../gates.md:39-41` · `docs/system/tooling/selfheal.md` ·
`docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` (4 supersede pointers) ·
`tests/test_selfheal_guards.py`

**The six hooks-door prose sites** (each must end up saying the SAME thing):
1. `.claude/rules/selfheal.md` doors table — the `Hooks + gates` row becomes:
   `**OPEN — battery-gated:** the hook's manifest battery must run green in the same change; a red battery reverts it; re-stamp \`.claude/approved-config.sha256\`; journal + own commit. NEW hook WIRING and \`settings.json\` stay the owner's.`
   Add one line under the table: `The \`state\` table is the source of truth for door values; this table mirrors it (drift-locked).`
2. `.claude/rules/process.md:60` — `\`.claude/settings.json\` is READ-ONLY … \`.claude/hooks/*\` are OPEN behind their battery (doors table).`
3. `CLAUDE.md:20` — `Doors — \`settings.json\` + prod brains (\`ai/**\`): owner's button ONLY. Hooks: open behind their battery. Every other estate door: the table in \`.claude/rules/selfheal.md\`.`
4. `harden-skill/SKILL.md:42-43` · 5. `hooks.md:81` · 6. `gates.md:39-41` — replace
   "owner-governed / owner click" for hooks with the battery-gated contract, keeping
   `settings.json` and NEW wiring owner-only.

**Spec sync** (`docs/system/tooling/selfheal.md`, via `harden-skill/spec-template.md` — Read it
in FULL and run its self-review gate): the `repairs` status list · the new columns · the doors
map + per-kind state keys · the Saturday order (+ the battery sweep) · the journaling lanes ·
§For the owner (how the report reaches him, the trial, veto = git revert) · a new §Batteries and
§Trial. This is the phase's knowledge-sync deliverable — a bare "sync the docs" is a placeholder,
so the enumeration above IS the task.

**Guards** — write `test_doors_table_matches_the_state_keys` in `tests/test_selfheal_guards.py`
FIRST (parse the `## Doors` table of `.claude/rules/selfheal.md`; assert its rows map 1:1 onto
`interlocks.DOOR_KEYS`) → it FAILS against today's 7-row table; then edit the table → PASS. Add
`test_hooks_door_prose_agrees_across_all_six_sites` (each of the six files must contain the
literal `battery-gated`, and none may still say the hooks door is the owner's button). No xfail
markers remain anywhere in the phase.

**Fresh-reader ambiguity check (owner 2026-07-27, MANDATORY for EVERY rule edit)** — as the LAST
step before the commit, dispatch ONE fresh zero-context reader subagent
(`description` ending in `[sonnet]` per `.claude/rules/agent-models.md`) over the edited
`.claude/rules/selfheal.md` + `process.md` + `CLAUDE.md`, asking only «что двусмысленно?». THIS
session fixes what it finds (never the reader), then commits. This is the one sanctioned subagent
in the whole phase.

**TDD steps**
1. Write `test_hooks_door_prose_agrees_across_all_six_sites` → FAIL. Edit the six sites → PASS.
2. `wc -l < .claude/rules/selfheal.md` → **≤ 100**; `wc -l < CLAUDE.md` → **≤ 60**
   (`test_claude_md_rewrite_shape`).
3. Sync the spec per `spec-template.md`; run its self-review gate.
4. Add the four supersede pointers to the bootstrap design (D18 · D22.4 · D25 · D27.2) —
   one line each: `→ superseded for this point by 2026-07-28-selfheal-f5a-design.md`.
5. Fresh-reader subagent; apply its findings.
6. `uv run pytest tests/ -q` → green; `/lint` clean; `wc -l tooling/selfheal/engine/conductor.py`
   → **< 900** (C4 budget).
7. Commit: `f5a(T20): the estate says one thing about the hooks door; the spec matches the code`.

**Definition of Done** — all six prose sites agree; the doors table and the `state` keys are
drift-locked to each other; the spec describes the shipped machine; the bootstrap design points
at its successor; no rule exceeds its cap.

**Risk / rollback** — a rules edit without its guard trips `rules-gate.sh`. Every promise added
above cites its guard test in the same line, which is exactly what the gate checks.

---

## 7. Spec-coverage map (design → tasks)

| Design change | Tasks |
|---|---|
| 1 — queue-entry contract + close-with-reason (migration 002) | T2 · T3 · T6 |
| 2 — writer-conformance sweep | T4 (+ T3's `RepairSeed.action`) |
| 3 — one-time re-sort pass | T5 |
| 4 — journal lanes + friction counter + promotion + expiry | T7 · T8 |
| 5 — per-kind doors, mechanical | T9 (mechanics) · T20 (the doors-table ↔ `state` drift-lock) |
| 6 — hooks-door mechanics (manifest · judge · dual rerun · belt · diff-scope · new batteries · sweep) | T10 · T11 · T12 · T13 · T14 · T15 · T17 |
| 7 — trial mode | T16 |
| 8 — the report | T18 (+ T3's `mark_report_shown`, T17's checker re-escalation) |
| 9 — retro contract rewrite | T19 |
| 10 — prose/spec/registry sync + guards | T20 (+ the per-task drift-locks in T10/T12) |
| S1 the DB refuses an unlaunchable row | T6 |
| S2 a hook defect repaired same-night, battery-gated, auto-reverted on red | T14 · T15 |
| S3 zero rows in states nothing reads | T5 · T6 · T8 · T19 |
| S4 the first session after a run shows the numbers; a missing report re-escalates | T18 · T17 |
| S5 the owner's touchpoints are exactly breaker · trial ok · veto · settings/wiring | T9 · T16 · T18 · T20 |

No orphan requirement; no orphan task (every task above maps to a design row or a success
criterion).

---

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design §3 row and every §1.4 success criterion maps to a task in
  the §7 coverage map; terminology matches the design and the code (`equipped` = action+probe+
  artifact, `ripe` = 3 distinct-day hits in 60 d, `battery_red` = exit 1, `battery_error` =
  runner failure) and the new names follow the `dry` glossary shapes (§2 Norms).
- [x] COMPLETENESS: PASS — coverage map has no orphans; every branch has a task and a test
  (battery green/red/infra-red/error · door open/closed/unknown · trial on/off · friction
  same-day/distinct-day/window-expired · close labels ×3 · diff-scope accept/reject); the
  Clarify log C1–C12 ends with "Nothing open".
- [x] GRANULARITY: PASS — 20 tasks, each independently testable and reviewer-rejectable, each
  with its own commit; the largest (T12, three batteries) is split by file with a per-file
  non-vacuity proof; no placeholder text anywhere ("TBD"/"handle errors"/"etc." appear nowhere).
- [x] DEPENDENCY: PASS — the §5 graph is topological and was re-checked against the tasks'
  actual file sets after the final numbering; `[P]` marks only genuinely independent tasks
  (T7/T8 touch `journal.py`+`retro.py` respectively; T11/T12/T13 touch disjoint files; T16 is
  alone on the trial). The one order I had to TIGHTEN during self-verify: T18's report flag reads
  `_Tally.sweep_findings`, which T17 introduces — so T17 lost its `[P]` and now precedes T18.
  The migration is split expand (T2) → data (T5) → contract (T6) per `.claude/rules/database.md`
  §19; no strict-xfail is used anywhere (T10's coverage gap rides the shrink-only allowlist
  instead, and the doors-table lock moved to T20 where the table is written).
- [x] TESTABILITY: PASS — every task names its test file, its failing test, the exact run command
  (`uv run pytest <path> -q`, `bash tooling/selfheal/batteries/<file>.sh`, the psql verification
  queries) and the expected output.
- [x] FRESH-EXECUTOR: PASS — §1 briefs the stack and the constraints with values, §3 carries every
  external fact with its source, §4 closes every ambiguity, and each task states files ·
  interfaces with signatures · steps · DoD · risk. No question is left for the executor.
- [x] SAFETY: PASS — T5 (the only irreversible step) takes a `pg_dump` first and states its
  restore command; T6 normalizes defensively rather than aborting; T15 and T18 both touch
  owner-governed surfaces and each states its re-stamp + battery proof; every other task rolls
  back with `git revert`.
- [N/A] RELOCATIONS: N/A — the phase moves exactly ONE file's contents (T1, `conductor.py` →
  `engine/works.py`) and that is an intra-package extraction, not a path relocation: the only
  external references are `tests/tooling/selfheal/engine/test_conductor.py:797,801`, both
  enumerated in T1 (`grep -rn "build_retro_digest\|_ingest_\|_run_works" tests tooling` returns
  exactly those two plus in-file uses — run this session).
- [x] OBSERVABILITY: PASS — §2 Norms enumerates 17 new paired `*_started`/`*_completed` event
  names plus four per-reason skip events, each carrying `run_id` and `repair_id`; the park-wide
  pairing guard (`tests/test_rule_guards_drift.py:165`) enforces the pairing mechanically; run
  meta gains per-reason skip counts so an operator can reconstruct why each row was passed over.
- [x] ERROR-SURFACING: PASS — the conductor runs outside the bot process (systemd timer), so §2
  states the surfacing contract explicitly: `logger.exception`/`warning` on every failure path
  AND a DB row the chat report renders; `battery_infra_red` and the unreported-run finding both
  auto-open queue rows so an infrastructure failure becomes visible work rather than a silent
  skip; nothing here is reachable from a user-facing bot path, so no bilingual fallback applies.
- [x] GROUND-TRUTH: PASS — §3 fills the ledger for every named dependency: PG 18 `NOT VALID` /
  `VALIDATE` semantics and locks (context7 → postgresql.org/docs/18/sql-altertable.html),
  `asyncpg.CheckViolationError`/`UniqueViolationError`, the CLI `--disallowedTools` variadic
  shape and version 2.1.220 (`claude --help`, `claude --version`), plus 13 internal facts read
  from the code with file:line. No fact is deferred to Execute; nothing is answered from memory.
- [x] CROSS-REFS: PASS — grepped the finished document for every internal pointer after the final
  numbering: task references (T1–T20) all resolve, the Clarify ids C1–C12 are each cited where
  used (C1→T6, C2→T15/T20, C3→T9, C4→T1, C5→T2, C6/C7→T7, C8→T18, C9→T4, C10→T16, C11→T10/T12,
  C12→§1), the design §-refs (§2.2 · §4.1–§4.10 · §5 G1–G10 · §7) exist in the design file, and
  every `file:line` citation was read this session.
- [x] RED-FIXTURES: PASS — the four non-trivial RED claims were PROVEN red by a live probe this
  session (`/tmp/claude-0/.../red_probe_f5a.py`): a fresh DB applies **1** migration (T2 pins 2);
  an actionless, probeless, artifactless `open` row is **ACCEPTED** today (T6); `close_label` /
  `close_reason` / `result_summary` are **absent** (T2); `status='closed'` is **rejected** today
  (T2); a batteryless HOOK row is **launchable** today and `split_ready` takes no door argument
  (T9). `session-start.sh` printing `unreviewed-fixed=22` was proven by running the hook (T18).
  Everything else is new-module ImportError (exempt): `engine/works.py`, `engine/batteries.py`,
  `manifest.json`, the four new batteries, `close_repair`/`equip_repair`/`mark_report_shown`,
  `merge_friction_hit`, `expire_stale_rows`, `validate_diff_scope`, `branch_for_trial`.
- [x] PATH-PIN: PASS — every cited path was verified to exist this session (`ls`/`Read`/`grep`):
  the 12 `tooling/selfheal/**` modules, `db/migrations/001_init.sql`, the three batteries, the 22
  files in `.claude/hooks/`, the 8 rules, `.claude/commands/process-retro.md`, the 5 harden-skill
  parts, `docs/system/tooling/selfheal.md`, the 20 selfheal test files, `tests/test_selfheal_guards.py`,
  `tests/test_hook_wiring_drift.py`, `tests/test_rule_guards_drift.py`, `tests/test_skill_size_drift.py`,
  `tests/tooling/dry/test_size_ratchets.py`, `/root/selfheal-holdback/decoys/*.md` (2 files).
  Files that do not exist yet are marked «created by Task N» in their task headers (NEW).
- [x] BLAST-GREP: PASS — this phase adds no DI dependency and touches no container graph, so the
  Dishka half is N/A by construction (`grep -rn "make_async_container" tooling/selfheal` → one
  hit, `seed_repairs.py:292`, and it is quoted evidence TEXT inside a repair row, not a container
  construction).
  The counts/inventories/ratchets/guards it DOES invalidate were each enumerated and given a task
  line: `test_migrate.py`'s `applied == 1` → 3 (T2, T6) · `test_model_sql_sync.py`'s
  regex-over-001 → `pg_constraint` (T2, C5) · `test_seed_repairs.py`'s 22/3/3 status counter
  (T4) · `test_seed_estate.py:85-86`'s battery flags (T10) · `test_packages.py:774-788`'s
  `owner_reviewed` retirement (T6) · the five test fixtures inserting unlaunchable `open` rows
  (T4) · the `split_ready` property test and every `QueuedRepair(` construction (T9) ·
  `battery-b.sh:32` + `battery-c.sh:385-401`'s `unreviewed-fixed` greps (T18) ·
  `test_selfheal_guards.py::test_settings_and_hooks_match_owner_approved_sha` + `battery-b §3b`
  (the sha re-stamp, T15/T18, C2) · the **1000-line file cap** with `conductor.py` at 987 (T1,
  C4) · the **100-line rule cap** with `selfheal.md` at 87 (T18/T20) · the 250-line
  skill/command cap for `process-retro.md` (T19) · the shrink-only `# noqa` ratchet (no new
  suppression anywhere — §2). Top-level guards naming selfheal are exactly
  `tests/test_selfheal_guards.py` and `tests/test_harden_inventory_drift.py`
  (`grep -rln "selfheal" tests/*.py`); the latter pins only harden-skill FILE NAMES and permits
  additions, so T20's content edits cannot trip it. `tests/test_hook_wiring_drift.py` is reached
  from T10's coverage lock (it supplies the wired-hook definition) and is otherwise unaffected —
  the new batteries live under `tooling/selfheal/batteries/`, not `.claude/hooks/`.
- [x] REUSE-CATALOG: PASS — §1.6 carries the line: cards read (all seven `cards-*.md` shards) +
  `docs/system/dry-registry.md` + the `docs/system/dry-symbols/` listing (no `tooling/` shard
  exists); nearest components named and rejected with reasons (`libs/core/i18n`,
  `libs/models/enums.py`, `board_service`'s idempotent-resume); the reuse is of the machine's own
  mechanisms, each named; the design's probe report
  (`others/research/reuse-probe-f5a-2026-07-28.txt`) is cited and no re-run was needed because
  Plan introduces no concept outside its query set.
