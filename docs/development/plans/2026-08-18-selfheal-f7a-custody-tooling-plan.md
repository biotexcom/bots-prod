# selfheal-f7a — custody tooling · TDD plan

Design: `docs/development/plans/2026-08-18-selfheal-f7a-custody-tooling-design.md`
(READ IN FULL first — every A-section is load-bearing).
Sibling: `docs/development/plans/2026-08-18-selfheal-f7b-skills-move-design.md` §4/§5
(the boundary: what this phase must NOT do).
Hand-off: `docs/development/handoff/selfheal-f7a-custody-tooling.md`.

Twenty tasks, each its own commit. Code only — this phase touches no skill CONTENT
and moves no file into or out of `.claude/skills/`.

---

# 1. Context briefing

## What this phase is

The machine watches its instruction estate through one registry table
(`artifacts` in the `selfheal` DB) and one weekly scan (`checker.py`). Both were
built when every knowledge skill lived OUTSIDE the repo, so both select their
work **by address** (`path LIKE '/%'`) rather than by what the artifact IS. f7b
moves 27 skills into the repo; the moment it does, those skills fall out of the
freshness regime while the tree looks perfect. This phase rewires the custody
BEFORE anything moves, plus the per-part registry grain, the trigger probe bank
and its runner, three guards, and the passport migration script f7b will run.

## Architecture in one screen

```
tooling/selfheal/
  seed_estate.py     MARK: walk the estate → ArtifactSeed per artifact → upsert
                     SWEEP: rows not seen twice in a row get invalid_at
  store.py           the ONLY module that INSERTs; _UPSERT_ARTIFACT, stamp_passport
  checker.py         weekly scan: symbol drift (cmd: probe) + TTL expiry (text:
                     probe) + queue a passport audit for an unpassported skill
  model.py           closed sets as StrEnum, mirrored by SQL CHECKs
  db/migrations/     001…008 applied in filename order by db/migrate.py
  engine/
    repair_queue.py  _HOME_SKILL_SQL splits the queue into git lane / home lane
    home_estate.py   the home lane: passport AUDIT branch (read-only, conductor
                     stamps) + CONTENT FIX branch (backed up, witnessed)
    launchers.py     every `claude -p` argv the machine builds
    limits.py        FROZEN_LIMITS — the owner's numbers
    conductor.py     the Saturday run
tests/tooling/selfheal/**   mirrors the above
tests/test_skill_size_drift.py   the repo-wide skill/command file guards
```

## Global constraints (exact values)

- House cap **250** lines per `SKILL.md` / part / command; **100** per
  `.claude/rules/*.md` (`tests/test_skill_size_drift.py`).
- Newborn grace **14 days** (`checker.GRACE_DAYS`) — a row younger than that
  produces no findings. This is what absorbs the f7a→f7b transition (§Clarify C3).
- TTL defaults **fast 30 · medium 90 · slow 180** (`checker.DEFAULT_TTL_DAYS`);
  `rot_speed IS NULL` ⇒ `_ttl_days()` returns `None` ⇒ never TTL-checked.
- Audit cap **4 → 8** per run (owner 2026-08-18), budget **$8** unchanged.
- Line length **≤88** (ruff), `mypy --strict` on `apps libs main.py`; `tooling/`
  and `tests/` are NOT maintained mypy surfaces (`testing.md` §Mypy scope) — but
  every NEW error this phase introduces is fixed (`/lint` is diff-scoped), and
  `tests/` total stays ≤ **24** (`_TESTS_MYPY_CEILING`).
- Test command: `uv run pytest tests/` — the one canonical command.
- The selfheal DB tests need the dedicated test-PG container
  (`docker compose -f deployment/dev/compose.test.yaml up -d`), else they skip.

## Live measurements (re-derived 2026-08-18, this session — commands included)

| Fact | Value | How measured |
|---|---|---|
| skill rows / passports | 70 / 25 | `psql -d selfheal -c "SELECT kind, category, count(*), count(verified_at) FROM artifacts WHERE invalid_at IS NULL GROUP BY 1,2"` |
| by category | knowledge 24 (22 passports, all 24 clocked) · process 7 · utility 6 (3 passports) · user_behavior 33 | same query |
| command rows / passports / clocks | 10 / 0 / 0 | same query |
| repo skills on disk | 10 heads (5 `dev-*`, `dry`, `harden-skill`, `webapp-audit/lint/test`) | `ls .claude/skills/` |
| home skills on disk | 27 heads (+13 `*-workspace` dirs, +1 broken symlink) | `ls ~/.claude/skills/` |
| **part files under a registered head** | **139** = 112 home + 27 repo | the script in §Clarify C5 |
| design's "191 parts" | 191 = 139 + **79 `*-workspace` files** belonging to no head | same script |
| probe banks | 4 files × 20 questions = **80**, shape `[{query, should_trigger}]` | `find ~/.claude /root/clinic-bot/others -name trigger-eval.json` |
| next selfheal migration | **009** (008 is the last) | `ls tooling/selfheal/db/migrations/` |
| `artifacts` columns present | `verified_at`, `verified_version`, `rot_speed`, `rot_ttl_days`, `owner_pinned`, `invalid_at`, `has_probe_bank` — all but `parent_id` | `001_init.sql` DDL |
| live repairs to re-point | 1202 `skill_content_stale` on `/root/.claude/skills/postgres-patterns` (also open: 1002, 1200; shadowing: 457, 776, 999, 1000, 1001) | `psql -d selfheal -c "SELECT … WHERE status IN ('open','waiting','shadowing')"` |
| doors | `doors=open`; `door_skill/command/hook/tool/rule/claude_md=open`; `door_brain/memory=closed` | `psql -d selfheal -c "SELECT key,value FROM state"` |
| hooks with a battery | **22 / 22, 0 uncovered** (23/23 before `skill-eval.sh` was removed on the owner's word — commit `08e164188`) | `tooling/selfheal/batteries/manifest.json` |
| anchored `](x.md#y)` links in ANY skill | **0** | `grep -rhoE "\]\([^)]+\.md#[^)]+\)" .claude/skills ~/.claude/skills` |
| session-visible skills inside this repo | **90** (`system/init` event's `skills` array) | the live probe in §Clarify C9 |

**Two design numbers are corrected by this plan** (the hand-off ordered the
re-derivation): the part count (139, not 191 — §C5) and nothing else; every
other design figure re-measured true.

## Read FIRST (zero-context executor)

1. The design doc IN FULL, `§A1`–`§A8`.
2. `tooling/selfheal/checker.py` — `run_checker` (the passport branch),
   `_ttl_days`, `scan_artifact`, `_LIVE_ARTIFACTS`.
3. `tooling/selfheal/seed_estate.py` — `_project_skill_category`,
   `enumerate_estate`, `sweep_vanished`, `_repo_seed`.
4. `tooling/selfheal/store.py` — `ArtifactSeed`, `_UPSERT_ARTIFACT`,
   `upsert_artifact`, `stamp_passport`.
5. `tooling/selfheal/engine/repair_queue.py` — `_HOME_SKILL_SQL`, `_SELECT_QUEUE`,
   `is_home_skill`.
6. `tooling/selfheal/engine/home_estate.py` — `PASSPORT_CLASSES`,
   `run_passport_audit`, `_stamp`, `run_home_skill_repairs`, `_work_one`.
7. `docs/system/tooling/selfheal.md` — the shipped-state spec (the knowledge-sync
   target; its «home lane» section states a rule this phase changes).
8. `.claude/rules/selfheal.md` (doors + the repair spine) and
   `.claude/rules/process.md` (hard boundaries: hooks are battery-gated,
   `settings.json` is the owner's button).

## Skill audit trail (§2 of `dev-plan`)

READ IN FULL:
- `python-idioms` — every line's style; guard clauses, frozen dataclasses,
  `dict.get` vs `is None`, no bare `except`, `enumerate`/comprehensions.
- `error-handling-patterns` — narrow catches, `raise X from e`, log-OR-raise,
  minimal try scope; the migration script and the runner both touch subprocess +
  DB boundaries.
- `structured-logging` — snake_case event names, kwargs never f-strings,
  `log.exception` at the handling site. Every new code path emits its event.
- `python-testing-strategies` — TDD shape, AAA, `@pytest_asyncio.fixture`,
  factory fixtures, no sleeps, mock at the boundary (the runner's model call).
- `postgres-patterns` (File Map: SQL / migrations) — `$1` params never
  interpolation, `bigint`, index every FK column, UPSERT over check-then-insert,
  specific asyncpg exceptions.

READ (topic-triggered):
- `python-layered-architecture` — placement of the ONE new module tree
  (`tooling/skills/`): a tool, not a lib; no import from `apps/`/`libs/`.
- `test-quality` — the guards are the phase's product; each needs a red fixture,
  which is this skill's own "a test that cannot fail is not a test".

SKIPPED with proof:
- `telegram-features`, `telegram-webapp`, `mock-telegram-server`, `webapp-*`,
  `ios-telegram-style`, `mobile-form-ux`, `js-performance`, `vanilla-js-modern`
  — no bot handler, no Telegram API call, no webapp file:
  `grep -rn "aiogram\|Bot(" tooling/selfheal tooling/skills` → no hit (the second
  path does not exist yet and is created by this plan as pure stdlib + asyncpg).
- `redis-patterns` — no Redis in `tooling/selfheal/**`
  (`grep -rn "redis" tooling/selfheal --include=*.py` → 0).
- `fastapi-patterns` — no route touched.
- `docker-patterns` / `docker-networking-images` — no compose or image change.
- `async-python-patterns` — no new concurrency primitive; the runner's only
  parallelism is a bounded `ThreadPoolExecutor`/`asyncio.Semaphore` copied from
  the existing engine shape (T12 states which).
- `python-performance` — nothing on a hot path; the seeder's extra walk is ~139
  file stats once per Saturday.

### Catalog check (REUSE-CATALOG ledger)

The `dry` skill's own **zone-scope carve-out** (`.claude/skills/dry/SKILL.md` §4)
governs here: this phase's WHOLE zone is `tooling/**`, `tests/**` and one hook —
outside `SCAN_ROOTS = ('apps','libs')`, and `docs/system/dry-registry.md` holds
zero `tooling.*` rows. The carve-out requires the mechanical probe anyway and the
probe's OWN output recorded:

```
uv run python -m tooling.dry.probe.reuse_probe "trigger probe bank runner skill \
description guard artifact part parent registry migration passport" --area tooling

SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols == (7 of 291) ContactInProgramWriter.lock_contact_on_conn ·
   ManagerAuthChecker · TopicService.ensure_personal_topic · BatchInfo ·
   TopicTurnConductor.register_runner
== similar FEATURES == (7 of 28) docs/system/apps/** specs and logging registries
== catalog cards == card `libs.flows.topic_turns` → cards-libs-flows.md
== duplicate families in your area ==
families in your area: 0 (repo total: 22)
```

**cards `*.md` shards: SKIPPED under the carve-out** — zone `tooling/` +
`tests/` is outside SCAN_ROOTS and the probe reports `families in your area: 0`.
The nearest named hits are bot-domain (a contact row-lock, a forum-topic service,
the per-topic turn conductor): none is a registry, a passport, a file-tree walk
or a trigger evaluator, so nothing is reusable and no extraction moment fires.
The design's own probe run (same query family, unscoped) reached the same verdict.

**What IS reused rather than written** (the design's "extend, no new component"):
`ArtifactSeed`/`upsert_artifact` (one new field), `_repo_seed`,
`sweep_vanished`'s strike machinery, `_ttl_days`'s existing NULL-clock branch,
`passport_audit_seed`, `run_passport_audit` + `_stamp` (the conductor-stamps
mechanic), `_SELECT_QUEUE` (one new disjunct), `iter_repo_files` (the sanctioned
repo walk), `run_claude`+`Launch` (the runner's subprocess contract),
`tests/tooling/selfheal/conftest.py::selfheal_pool`.

**Symbol shards:** `docs/system/dry-symbols/` has one shard per app +`libs.md`,
none for `tooling/` — grepped `libs.md` for the new public names anyway
(`grep -inE "parent_id|probe_bank|trigger_bank|retired|orphan_parts" \
docs/system/dry-symbols/libs.md` → 0 hits), so no name collides with a libs symbol.

## Out of scope (do NOT do it here)

- ANY skill content move, split, rename or pointer conversion — f7b's.
- Authoring the four group `SKILL.md` index files — f7b's.
- The COMMAND freshness CHECK (a probe per command) — `selfheal-f10`'s (A5).
- Deleting the `*-workspace` dirs or the broken `supabase-postgres-best-practices`
  symlink — f7b B6's (this phase only COPIES their banks out).
- `.claude/settings.json` — the owner's button, forever. It was edited ONCE, in
  `08e164188`, on his explicit word in chat and for that one change only (§C10);
  no task in this plan opens it again.
- Setting `artifacts.has_probe_bank` for the four banked skills — noted, not
  done: nothing reads that column yet, and inventing a writer is scope the
  design does not ask for.
- Deleting the home lane's engine code — f7b B6 journal, after two clean Saturdays.

---

# 2. Norms & Safeguards

- **Naming** (`dry` §3 — the name is the search key): `parent_path` /
  `parent_id` (K8s owner-reference vocabulary, as the design cites),
  `orphan_parts` (the K8s "orphan" verb), `register_parts`, `trigger_bank`,
  `score_bank`, `retired.json`. No abbreviations.
- **Types** — closed sets are `StrEnum`/`Literal`, never bare `str`; constant
  collections are `frozenset`; new data shapes are frozen dataclasses with
  `slots=True`; absence is `| None`, never a sentinel string. Every new function
  is fully annotated (the modules run under `mypy --strict` locally even though
  `tooling/` is not the maintained surface).
- **Logging** — every new code path emits a snake_case event with kwargs:
  `estate_parts_registered(count=…)`, `artifact_parts_orphaned(head=…, parts=…)`,
  `passport_audit_queued` (existing, now also fires for repo knowledge skills),
  `trigger_bank_scored(model=…, hits=…, total=…)`,
  `passport_migration_repointed(rows=…)`. No f-strings inside a log call.
- **Errors** — the migration script and the runner catch NARROW types
  (`asyncpg.PostgresError`, `OSError`, `json.JSONDecodeError`,
  `subprocess.TimeoutExpired`) and chain with `from e`. Neither swallows: a
  failure is logged at the handling site and the process exits non-zero.
- **SQL** — `$1` parameters only; the one dynamic identifier anywhere in the
  phase is none. FK columns get an index in the same migration.
- **Invariants that must never break**
  1. The seeder NEVER clears a passport: `verified_version`/`verified_at` stay
     `COALESCE(EXCLUDED.…, artifacts.…)` in `_UPSERT_ARTIFACT`.
  2. A registry row is never SQL-DELETEd — retirement is `invalid_at` (that is
     why the cascade lives in the sweep path, not in an FK).
  3. The estate refresh never touches `state.doors` (`close_doors=False` at run
     time) and never overwrites a per-kind door.
  4. A row with NO clock is off the freshness regime entirely: no TTL finding
     (already true) and, from T6, no passport-audit row either.
  5. `.claude/settings.json` is not opened by any task (its one edit was the
     owner's own call and already landed — §C10).
  6. Every hook edit re-stamps `.claude/approved-config.sha256` and runs its
     manifest battery green IN THE SAME COMMIT.

---

# 3. Clarify log — every ambiguity, resolved

**C1 · Which repo skills are `knowledge`?** A1.2 says "give repo skills a
knowledge category" without a rule. Resolution: mirror the HOME branch exactly.
`_project_skill_category` keeps `process` (`dev-*`, `dry`, `harden-skill`), gains
`_UTILITY_REPO_SKILLS = frozenset({"webapp-audit", "webapp-lint", "webapp-test"})`
— the repo twin of `_UTILITY_GLOBAL_SKILLS` — and everything else DEFAULTS to
`knowledge`. Why the default flips rather than an explicit knowledge list: f7b's
four group names would otherwise be hardcoded here, which is grill finding 2's
exact mistake in a second place. Measured safe: the 10 repo heads today are 7
process + 3 utility, so the flip changes ZERO live rows (T5's drift-lock pins that).

**C2 · Do repo knowledge skills get a clock?** They must, or A1.1's selection
switch queues nothing (C3 makes a clock the queue's precondition). Resolution:
the repo skill branch mirrors `_ROT.get(name, RotSpeed.SLOW)` — knowledge repo
skills seed `slow` (180 d) unless a future override says otherwise; process and
utility repo skills stay clockless, as today.

**C3 · What stops a 139-row audit stampede the week f7a lands?** Registering
parts makes each part an unpassported knowledge row, and today's queue rule is
"unpassported skill ⇒ queue an audit". That would file ~139 rows against files
f7b moves days later, and burn 8 paid audits per Saturday on them. Resolution —
ONE rule that also settles A3.4 and A5: **a row with no clock is off the
freshness regime.** The passport queue gains `and _ttl_days(row) is not None`.
Consequences, all wanted:
- parts seed CLOCKLESS (`rot_speed=NULL`) → registered, cascade-able, citation-
  scanned, but never audited until f7b sets each part's clock deliberately —
  which is literally A3.4 ("the clock is set per part at registration, not by a
  blanket default");
- commands may CARRY `verified_at`/`rot_speed` without the checker acting on
  them, so A5's "the record here, the check in f10" needs no kind-specific
  special case;
- the 27 home heads keep their behaviour (all 24 knowledge rows are clocked;
  the 2 unpassported ones stay queued — verified live).
Symbol-drift findings on new part rows are separately absorbed by the existing
14-day newborn grace, inside which f7b lands.

**C4 · Are parts a new `kind`?** No. A part is `kind='skill'` with
`parent_id IS NOT NULL`. A `kind='part'` would need a CHECK-widening migration
plus a decision at every kind consumer (`door_key_for`, both queue predicates,
`_UNSWEEPABLE_KINDS`, the spec's kind table) for zero gain — the design declares
exactly ONE new column.

**C5 · How many parts?** The design says 191. Re-measured:

```python
from pathlib import Path
def parts(root):
    return sum(len([p for p in h.parent.rglob("*.md") if p.name != "SKILL.md"])
               for h in sorted(root.glob("*/SKILL.md")))
parts(Path.home()/".claude/skills")            # 112
parts(Path("/root/clinic-bot/.claude/skills")) # 27
```

139 parts belong to a registered head; the remaining 79 live inside
`*-workspace` directories that have no `SKILL.md`, so they are parts of nothing
and f7b B6 deletes them. The plan registers 139 and states that number in T3's DoD.

**C6 · What does "cascade on delete" mean mechanically?** `invalid_at`
propagation inside `sweep_vanished`: when a head's second consecutive miss
retires it, its live parts are invalidated in the SAME `UPDATE`. Plus an explicit
`orphan_parts(pool, head_id)` for the superseded-not-retired case (K8s' orphan
option), used by nothing in f7a and called by f7b's migration when a head is
replaced rather than deleted. An `ON DELETE CASCADE` FK is forbidden here — no
row is ever DELETEd, so it would read as done and never fire (grill 3).

**C7 · Where do repo-knowledge passport rows get WORKED?** A1.3 says "in the
Saturday works, with the conductor stamping passports as the home lane does".
Resolution: no new leg. `_HOME_SKILL_SQL` gains one disjunct so the audit lane
also fetches `repair_class IN ('passport_missing','rot_ttl_expired')` rows whose
artifact is `kind='skill' AND category='knowledge'` (any path). Rejected
alternative: a new works leg — it would duplicate `run_passport_audit`, the
fact-sheet build and the stamp gate for no behavioural difference. Repo skills'
CONTENT fixes stay in the git lane, which can commit; only the read-only audit
moves. One consequence to implement: `build_passport_audit_launch` sets
`cwd=Path(artifact_path)`, which is absolute for a home skill and RELATIVE for a
repo one — it must resolve against the repo root (T8).

**C8 · Build the runner or bend `skill-creator`'s `run_eval.py`?** (The design
left exactly this fork to Plan.) **BUILD**, borrowing its proven mechanic.
Evidence for bending: `run_eval.py` (310 lines,
`~/.claude/plugins/cache/claude-plugins-official/skill-creator/<hash>/skills/
skill-creator/scripts/run_eval.py`) already does query → `claude -p
--output-format stream-json --include-partial-messages` → detect triggering.
Evidence against: (a) it lives under a plugin cache path whose directory is a
rotating content hash (`unknown`, `2101ccdd4f3e`, `f42c6edab38a`, … all present
today), so a permanent regime would depend on a path the next plugin update
renames; (b) it INJECTS a synthetic `.claude/commands/<name>-<uuid>.md` into the
project root to make the description visible — inside THIS repo that file is
watched by the size guard, the estate registry, `config-change-watchman.sh` and
the checker; (c) it answers "did MY description trigger", never "which skill
won", so it cannot record the baseline A2.5 needs; (d) it imports
`scripts.utils`, a sibling of the plugin. The runner we build is ~150 lines and
reuses our own `Launch`/`run_claude` contract.

**C9 · How does the runner measure honestly?** GROUND TRUTH, probed live
2026-08-18 (two `claude -p` runs, haiku, captured to
`…/scratchpad/probe-stream.jsonl`):
- the stream's `content_block_start` carries the tool NAME but an EMPTY `input`
  (the arguments arrive as `input_json_delta`), so the opened skill's name must
  be read from the completed `assistant` event's `content[].tool_use.input`;
- `system/init` carries `skills` — the full visible list (**90** in this repo) —
  so harness visibility is verifiable with ZERO model turns;
- **running the bank inside this repo measures the repo's process spine, not
  skill routing**: asked "add an inline keyboard button to the /start handler",
  the session ran `ls docs/development/handoff/` and read the f7a hand-off,
  because `CLAUDE.md` + the SessionStart hooks win the first turn.
Resolution: the runner materialises a THROWAWAY project directory under
`tmp_path`/`others/`, symlinks `<repo>/.claude/skills` into its `.claude/`, and
runs `claude -p` there — no `CLAUDE.md`, no hooks, no commands, no rules. The
same harness produces the baseline (today's estate) and f7b's re-run, so the two
numbers are comparable by construction. `--bare` and `--safe-mode` were both
checked and are unusable: `--bare` requires `ANTHROPIC_API_KEY` (we have none by
policy — `claude-budget.md`) and `--safe-mode` disables skills themselves.

**C10 · A6's hook half — SETTLED AND SHIPPED at Plan time, not at Execute.**
The plan originally scheduled a content edit whose own battery (`battery-info.sh`
scenarios 3–4, asserting the hook prints `GLOBAL SKILLS` and a `Path:` line)
would have gone red with it. Shown the measurement in chat, the owner ordered the
hook REMOVED outright and authorised the `settings.json` edit himself — so it
landed in commit `08e164188` rather than waiting: registration, script,
`battery-info.sh`, the manifest row, the spec's battery row; `battery-c.sh`
scenario 13f repointed at `battery-gates.sh`; `.claude/approved-config.sha256`
re-stamped (31 files, `sha256sum -c` clean); `battery-c: ALL PASS`;
`uv run pytest tests/` → 9979 passed. Journaled as repair 1210. **T17 therefore
keeps only its second half** (§C12). Both printed halves were duplicates: the
catalogue is handed over natively (`system/init` → 90 skills) and the
"use context7, not memory" line is already a law in `dev-plan` §2.

**C11 · Two of the three guards have no live data.** Zero anchored `.md#` links
and zero retired skill names exist today, so a naive implementation ships two
vacuously-green tests (ruler principle 3, naked promise; grill 7 for the second).
Every guard task therefore ships a RED FIXTURE positive control: the check
function is applied to a synthetic tree/manifest under `tmp_path` and MUST fail.

**C12 · A6's other half — the `disable-model-invocation` collision.**
`test_no_model_invocation_flags` keeps its EMPTY allowlist. f7b decision 5 turns
the three doing-skills into commands, and a command is invoked by name, so no
skill ever needs the flag. T17 records that in the test's docstring so the next
reader meets the settled answer instead of the collision.

**C13 · What exactly does the migration script re-point?** For each mapping row
(old absolute skill path → new part path): copy `verified_version`,
`verified_at`, `rot_speed` onto the new row, set `invalid_at = now()` on the old
one, and `UPDATE repairs SET artifact_id = <new> WHERE artifact_id = <old> AND
status <> 'closed'`. It does NOT rewrite `action`/`red_evidence` text: a
prescription naming old file paths is f7b's data problem, so the script REPORTS
those rows (count + ids) and leaves them. Many-to-one: the part inherits its
dominant source's stamp (named in the mapping file), the group head gets none.

**C14 · The cap change is an owner number.** `home_skill_repairs_per_run
4 → 8` is owner-set 2026-08-18; `test_limits.py` pins it and
`test_home_estate_audit.py:400` asserts `summary.planned == FROZEN_LIMITS.
home_skill_repairs_per_run == 4`. Both move in T9's commit, with the owner's date
in the comment — the drift-lock's whole purpose is that the number cannot move
without its evidence line.

**C15 · Which skill loops grow parts?** `enumerate_estate` emits skill rows from
THREE loops, not two — repo `.claude/skills/*/SKILL.md`, home
`~/.claude/skills/*/SKILL.md`, and PROD
`ai/surfaces/qa-assistant/*/skills/*/SKILL.md` (33 rows, `world=prod`,
`category='user_behavior'`). Parts are registered for the two DEV loops ONLY.
Reasons in order: `door_brain` is CLOSED, so a prod part row would be an
artifact the machine may never repair; the prod skills carry **0** part files
today (measured — `rglob("*.md")` minus `SKILL.md` over all 33 heads → 0), so
nothing is lost; and A3.1's motivation is the 139 files the checker cannot see,
every one of them DEV. T3 pins the exclusion with a fixture test rather than
leaving it to the reader's judgment.

Nothing is left open.

---

# 4. External-API verification ledger

No third-party library is added. The three external surfaces this phase touches,
each proven against a CURRENT source rather than memory:

| Surface | What was verified | How (2026-08-18) |
|---|---|---|
| `claude` CLI — stream shape | `system/init` carries `skills`/`slash_commands`; `assistant` events carry complete `tool_use.input`; `content_block_start` carries an EMPTY input | live run, captured JSONL (§C9) |
| `claude` CLI — isolation flags | `--bare` needs `ANTHROPIC_API_KEY`; `--safe-mode` disables skills; `--settings`, `--add-dir` exist | `claude --help` |
| asyncpg / PG18 — add a nullable self-FK | `ALTER TABLE … ADD COLUMN … bigint REFERENCES artifacts(id)` is a metadata-only change on a nullable column; FK columns are NOT auto-indexed | `postgres-patterns` CRITICAL 2 + `references/schema-design.md`; existing migrations 006/008 are the in-repo precedent |
| asyncpg — jsonb codec | both pools register it (`db/pool.py`, tests conftest); pass lists, never pre-dumped strings | `store.stamp_passport`'s own comment + `conftest._init_conn` |
| pytest-asyncio | `asyncio_mode = "auto"` → no `@pytest.mark.asyncio`; async fixtures use `@pytest_asyncio.fixture` | `pyproject.toml` + `testing.md` §1 |

The only fact deferred to Execute with an explicit verify hook: the exact
`input` key of the `Skill` tool call (`{"skill": "<name>"}` vs `{"name": …}`).
The live probe caught `Bash` and `Read` calls, not a `Skill` call, so T12 step 1
is a five-minute visibility probe (`claude -p "<a bank question>" --model haiku`
in the scratch harness) that prints the raw `tool_use` block BEFORE the parser is
written. Flagged here rather than guessed.

---

# 5. Task graph

```
T1 migration 009 (parent_id)
 └─ T2 ArtifactSeed.parent_path + store resolves it
     └─ T3 enumerate parts (139, DEV loops only)
         ├─ T4 cascade + orphan_parts
         ├─ T18 passport migration script
         └─ T5 repo skill category + clock
             └─ T6 checker: select by truth + the clock rule
                 ├─ T7 part-precedence guard
                 ├─ T8 audit lane widened (+ absolute cwd)
                 └─ T10 command passport survives the refresh
T9  cap 4 → 8                              [P]
T11 harvest the 4 banks + retired.json     [P]
 ├─ T12 the runner (+ scorer)
 │   └─ T13 the baseline, 3 models (paid)
 └─ T16 description-union guard
T14 → T15 → T16 → T17   SERIAL: all four edit tests/test_skill_size_drift.py
T19 knowledge-sync (spec) — after every code task
T20 journal + full-suite green — last
```

`[P]` = no file overlap with any other task, may run in any order. Only T9 and
T11 are `[P]`. **T14–T17 are deliberately NOT `[P]`**: T14, T15 and T16 add
guards to `tests/test_skill_size_drift.py` and T17 edits a docstring in the same
file — four parallel edits would collide. T16 additionally depends on T11's
`retired.json`. Before writing T16, check the file's line count: it is 100 lines
today and the three guards add ≈95, so it stays under its own 250-line house cap;
if it would cross, T16's guard moves to `tests/test_skill_descriptions.py` and
T17's docstring edit stays where it is.

T5 sits under T3 because its drift-lock filters heads by `parent_path is None` —
that field is born in T2 and used in T3.

---

# 6. Tasks

Every task: RED test first, run it, SEE it fail for the stated reason, implement
the minimum, run again, commit. `uv run pytest tests/` is the final gate of each
task; a task's own file may be used for the tight loop.

---

## T1 — migration 009: `artifacts.parent_id`

**Files:** `tooling/selfheal/db/migrations/009_artifact_parts.sql` (new) ·
`tests/tooling/selfheal/test_migrate.py` (extend).

**Interface (SQL):**

```sql
-- selfheal-f7a A3.2: a part file is a registry row of its own, owned by the
-- head whose SKILL.md it hangs from. Kubernetes owner references, minus the
-- FK cascade: registry rows are soft-invalidated (`invalid_at`), never
-- DELETEd, so an ON DELETE CASCADE would read as done and never fire. The
-- cascade lives in seed_estate.sweep_vanished instead.
ALTER TABLE artifacts ADD COLUMN parent_id bigint REFERENCES artifacts (id);
CREATE INDEX idx_artifacts_parent ON artifacts (parent_id)
    WHERE parent_id IS NOT NULL;
```

**TDD steps**
1. Add to `tests/tooling/selfheal/test_migrate.py`:

```python
async def test_migration_009_adds_parent_id_with_an_index(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)

    column = await selfheal_pool.fetchval(
        "SELECT data_type FROM information_schema.columns "
        "WHERE table_name = 'artifacts' AND column_name = 'parent_id'"
    )
    index = await selfheal_pool.fetchval(
        "SELECT indexdef FROM pg_indexes "
        "WHERE tablename = 'artifacts' AND indexname = 'idx_artifacts_parent'"
    )

    assert column == "bigint"
    assert index is not None, "an FK column with no index (postgres-patterns #2)"
```

2. `uv run pytest tests/tooling/selfheal/test_migrate.py -k parent_id` → FAILS
   (`assert None == 'bigint'`).
3. Write the migration file.
4. **Bump the hardcoded inventory in the SAME file**:
   `tests/tooling/selfheal/test_migrate.py:23` — `_MIGRATION_FILES = 8` → `9`,
   with its comment convention continued (`009: artifacts.parent_id`). Without
   this, `test_fresh_migrate_creates_six_tables` and `test_migrate_is_idempotent`
   both go red on `applied == 8`. (Found by the plan's own BLAST-GREP:
   `grep -rn "applied ==" tests/tooling/selfheal/` → one hit.)
5. Re-run → PASSES. Then `uv run pytest tests/tooling/selfheal/` → green
   (`test_model_sql_sync.py` is unaffected: no CHECK list changes).
6. `git add tooling/selfheal/db/migrations/009_artifact_parts.sql
   tests/tooling/selfheal/test_migrate.py && git commit -m "selfheal-f7a T1:
   artifacts.parent_id — the part → head owner reference"`

**DoD:** on a fresh migrated DB, `\d artifacts` shows
`parent_id | bigint | REFERENCES artifacts(id)` and
`idx_artifacts_parent` exists. Applying twice is a no-op (the runner tracks
filenames).

**Risk / rollback:** additive and nullable — no rewrite, no existing row
touched. Rollback = `ALTER TABLE artifacts DROP COLUMN parent_id;` plus deleting
the row from `applied_migrations`; never edit an applied migration
(`database.md` §18).

---

## T2 — `ArtifactSeed.parent_path` → `parent_id` at upsert

**Files:** `tooling/selfheal/store.py` · `tests/tooling/selfheal/test_store.py`.

**Interface:**

```python
@dataclass(frozen=True, slots=True)
class ArtifactSeed:
    ...
    #: The HEAD this row is a part of, as a registry path. Resolved to
    #: `parent_id` inside the upsert, so the seeder never needs an id.
    parent_path: str | None = None
```

`_UPSERT_ARTIFACT` gains `$13` and, in both the INSERT column list and the
`DO UPDATE SET`:

```sql
parent_id = (SELECT id FROM artifacts WHERE path = $13 AND invalid_at IS NULL)
```

**TDD steps**
1. RED, in `tests/tooling/selfheal/test_store.py`:

```python
async def test_upsert_resolves_the_parent_path_to_an_id(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    head_id = await store.upsert_artifact(
        ArtifactSeed(path=".claude/skills/x", world=World.DEV, kind=Kind.SKILL)
    )

    part_id = await store.upsert_artifact(
        ArtifactSeed(
            path=".claude/skills/x/part.md",
            world=World.DEV,
            kind=Kind.SKILL,
            parent_path=".claude/skills/x",
        )
    )

    assert await selfheal_pool.fetchval(
        "SELECT parent_id FROM artifacts WHERE id = $1", part_id
    ) == head_id


async def test_a_seed_without_a_parent_path_keeps_parent_id_null(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)

    head_id = await store.upsert_artifact(
        ArtifactSeed(path=".claude/rules/a.md", world=World.DEV, kind=Kind.RULE)
    )

    assert await selfheal_pool.fetchval(
        "SELECT parent_id FROM artifacts WHERE id = $1", head_id
    ) is None
```

2. Run → FAILS (`TypeError: unexpected keyword argument 'parent_path'`).
3. Implement: add the field, extend the SQL and the `upsert_artifact` argument
   list with `_clean(seed.parent_path)`.
4. Re-run; then `uv run pytest tests/tooling/selfheal/` — `packages.py`'s three
   `ArtifactSeed(...)` call sites keep working (the field has a default).
5. Commit: `"selfheal-f7a T2: a seed may name its head; the upsert resolves it"`

**DoD:** a part seeded before its head resolves `parent_id = NULL` (documented,
not a crash) — and T3 guarantees head-before-part ordering so it never happens
in the real walk; a part seeded after its head resolves the id; re-seeding is
idempotent.

**Risk:** the scalar subquery runs per upsert (≈180 rows/run) — measured
irrelevant. If a path is ambiguous it cannot be: `idx_artifacts_live_path` is
unique among live rows.

---

## T3 — register every part file (139 today)

**Files:** `tooling/selfheal/seed_estate.py` ·
`tests/tooling/selfheal/test_seed_estate.py`.

**Interface:**

```python
def _part_seeds(head_dir: Path, *, head_path: str, repo_root: Path | None
                ) -> list[ArtifactSeed]:
    """Every markdown part hanging off one skill head, clockless by default.

    A3.1/A3.4: the checker only ever read a directory's SKILL.md, so the parts
    were invisible to rot and symbol drift. They are registered with NO clock —
    a part whose volatile facts are pointers cannot rot, and f7b sets a clock
    per part deliberately (f7a only makes the clock recordable).

    `repo_root` is None for the HOME loop, whose paths are absolute; it builds
    ArtifactSeed directly rather than going through `_repo_seed`, which is
    repo-relative by contract and already carries six parameters.
    """
```

Called INSIDE the repo and home skill loops, immediately after each head, so the
head is always upserted first. Repo parts use repo-relative posix paths; home
parts use absolute paths (matching their head). The PROD skill loop
(`ai/surfaces/qa-assistant/*/skills/*/SKILL.md`) is deliberately NOT given parts
— §C15.

**TDD steps**
1. RED — extend `_fixture_tree` with a part and add:

```python
def test_parts_are_registered_under_their_head(tmp_path: Path) -> None:
    repo, home = _fixture_tree(tmp_path)
    _write(repo / ".claude/skills/dev-plan/file-map.md")
    _write(home / "skills/good/references/deep.md")

    by_path = {s.path: s for s in enumerate_estate(repo, home)}

    part = by_path[".claude/skills/dev-plan/file-map.md"]
    assert part.kind is Kind.SKILL
    assert part.parent_path == ".claude/skills/dev-plan"
    assert part.rot_speed is None, "a part is clockless until f7b sets its clock"
    home_part = by_path[str(home / "skills/good/references/deep.md")]
    assert home_part.parent_path == str(home / "skills/good")


def test_a_head_is_always_seeded_before_its_parts(tmp_path: Path) -> None:
    repo, home = _fixture_tree(tmp_path)
    _write(repo / ".claude/skills/dev-plan/file-map.md")

    paths = [s.path for s in enumerate_estate(repo, home)]

    assert paths.index(".claude/skills/dev-plan") < paths.index(
        ".claude/skills/dev-plan/file-map.md"
    )


def test_a_markdown_file_outside_every_head_is_not_a_part(tmp_path: Path) -> None:
    # The 79 `*-workspace` files: a directory with no SKILL.md is not a skill,
    # so its markdown belongs to no head and is never registered.
    repo, home = _fixture_tree(tmp_path)
    _write(home / "skills/bad-workspace/notes.md")

    paths = {s.path for s in enumerate_estate(repo, home)}

    assert str(home / "skills/bad-workspace/notes.md") not in paths


def test_a_prod_skill_gets_no_parts(tmp_path: Path) -> None:
    """§C15: `door_brain` is closed, so a prod part would be unrepairable.

    Zero prod parts exist today — this fixture is the only place the rule can
    be seen, which is exactly why it is written.
    """
    repo, home = _fixture_tree(tmp_path)
    _write(repo / "ai/surfaces/qa-assistant/call/skills/s1/extra.md")

    paths = {s.path for s in enumerate_estate(repo, home)}

    assert "ai/surfaces/qa-assistant/call/skills/s1" in paths
    assert "ai/surfaces/qa-assistant/call/skills/s1/extra.md" not in paths
```

2. Run → FAILS (`KeyError` on the two part paths; the prod test passes already
   and is the control that keeps it that way).
3. Implement `_part_seeds` + the two DEV call sites.
4. Update `test_enumerates_all_groups`'s expected set and
   `test_seed_estate_idempotent_and_seeds_doors`'s `12` to the new fixture count.
5. `uv run pytest tests/tooling/selfheal/` → green.
6. LIVE CHECK (evidence for the DoD, not a test):
   `uv run python -c "from pathlib import Path;
   from tooling.selfheal.seed_estate import enumerate_estate;
   s=enumerate_estate(Path('.'), Path.home()/'.claude');
   print(sum(1 for x in s if x.parent_path))"` → **139**.
7. Commit: `"selfheal-f7a T3: every part file joins the registry (139), clockless"`

**DoD:** `enumerate_estate` on the live tree yields 139 rows carrying
`parent_path` (112 absolute + 27 repo-relative), every one `rot_speed=None`;
`*-workspace` markdown yields none; heads precede their parts.

**Risk:** the registry grows by ~139 rows on the next estate refresh. They are
inert by C3 (no clock ⇒ no audit) and by the 14-day grace (no drift finding),
and `sweep_vanished` retires them normally once f7b deletes the files.

---

## T4 — cascade + the explicit orphan option

**Files:** `tooling/selfheal/seed_estate.py` ·
`tests/tooling/selfheal/test_estate_sweep.py`.

**Interface:**

```python
async def orphan_parts(pool: asyncpg.Pool, head_id: int) -> int:
    """Detach a head's parts instead of invalidating them (K8s' orphan option).

    For a head that is SUPERSEDED rather than retired — f7b replaces a head
    while its parts live on under a new one. Returns how many rows were detached.
    """
```

and inside `sweep_vanished`, in the retire branch, one extra statement in the
same transaction:

```sql
UPDATE artifacts SET invalid_at = now()
WHERE parent_id = $1 AND invalid_at IS NULL
```

**TDD steps**
1. RED:

```python
async def test_retiring_a_head_invalidates_its_parts(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.upsert_artifact(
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

    await sweep_vanished(selfheal_pool, present=set())  # first miss = a strike
    await sweep_vanished(selfheal_pool, present=set())  # second = retirement

    assert await selfheal_pool.fetchval(
        "SELECT invalid_at FROM artifacts WHERE id = $1", part
    ) is not None


async def test_orphan_parts_detaches_without_invalidating(
    selfheal_pool: asyncpg.Pool,
) -> None:
    ...  # same arrange; act: await orphan_parts(pool, head_id)
    # assert parent_id IS NULL and invalid_at IS NULL
```

2. Run → FAILS (part still live / no such function).
3. Implement both.
4. `uv run pytest tests/tooling/selfheal/test_estate_sweep.py` → green, then the
   whole selfheal suite.
5. Commit: `"selfheal-f7a T4: a retired head takes its parts with it; orphan is
   the explicit alternative"`

**DoD:** head retired ⇒ parts invalid in the same sweep; `orphan_parts` detaches
and leaves both rows live; a part that reappears has its own strike cleared by
the existing forgiveness branch.

**Risk:** a part whose head is momentarily absent (a mid-move tree) is protected
by the two-strike rule already governing the head.

---

## T5 — repo skills gain the knowledge category and a clock

**Files:** `tooling/selfheal/seed_estate.py` ·
`tests/tooling/selfheal/test_seed_estate.py`.

**Interface:**

```python
#: The repo twin of `_UTILITY_GLOBAL_SKILLS`: a repo skill that DOES something
#: to a target rather than answering a question. Knowledge is the default, so
#: f7b's four group folders arrive audited with no edit here (A1.2).
_UTILITY_REPO_SKILLS = frozenset({"webapp-audit", "webapp-lint", "webapp-test"})


def _project_skill_category(name: str) -> str:
    if name in _PROCESS_SKILL_NAMES or name.startswith(_PROCESS_SKILL_PREFIXES):
        return "process"
    if name in _UTILITY_REPO_SKILLS:
        return "utility"
    return "knowledge"
```

plus, in the repo skill seed, `rot_speed=RotSpeed.SLOW if category == "knowledge"
else None`.

**TDD steps**
1. RED — the failing test is the UNIT one over `_project_skill_category`, proven
   red at Plan time: `_project_skill_category("writing-python")` returns
   `"utility"` today (`uv run python -c "from tooling.selfheal.seed_estate
   import _project_skill_category as c; print(c('writing-python'))"` →
   `utility`). The drift-lock below is a CONTROL, green before and after —
   say so in its docstring, never call it the red:

```python
@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("dev-plan", "process"), ("dry", "process"), ("harden-skill", "process"),
        ("webapp-audit", "utility"), ("webapp-lint", "utility"),
        ("writing-python", "knowledge"), ("running-infra", "knowledge"),
    ],
)
def test_repo_skill_categories(name: str, expected: str) -> None:
    assert _project_skill_category(name) == expected
```

   and the live drift-lock (a control — it must stay green through the change):

```python
def test_the_live_repo_skills_keep_their_categories() -> None:
    """CONTROL, green before AND after: today's ten heads must not move.

    Measured 2026-08-18: 7 process + 3 utility, 0 knowledge — the same set the
    old default produced, which is why this test cannot be the RED one. A new
    repo skill lands as knowledge on purpose (that is what f7b's four groups
    need); a new DOING skill adds its name to _UTILITY_REPO_SKILLS.
    """
    repo_root = Path(__file__).resolve().parents[3]
    seeds = {
        s.path: s
        for s in enumerate_estate(repo_root, home=Path("/nonexistent"))
        if s.kind is Kind.SKILL and s.parent_path is None
    }

    by_category: dict[str, set[str]] = {}
    for path, seed in seeds.items():
        by_category.setdefault(seed.category or "", set()).add(Path(path).name)

    assert by_category["process"] == {
        "dev-design", "dev-execute", "dev-hand-off", "dev-plan",
        "dev-post-work", "dry", "harden-skill",
    }
    assert by_category["utility"] == {
        "webapp-audit", "webapp-lint", "webapp-test",
    }
    assert "knowledge" not in by_category, "no repo knowledge skill until f7b"
```

2. Run → the parametrized case FAILS on `writing-python`/`running-infra`
   (`'utility' != 'knowledge'`); the drift-lock passes.
3. Implement (`_UTILITY_REPO_SKILLS` + the flipped default + `rot_speed` on the
   repo skill seed — `_repo_seed` gains ONE parameter, taking it from 6 to 7,
   under the PLR0913 cap of 8).
4. Re-run: both green. `test_enumerates_all_groups` needs no change
   (`webapp-audit` stays `utility`).
5. Commit: `"selfheal-f7a T5: repo skills are knowledge by default, tools by name"`

**DoD:** the live tree's ten heads keep 7 process / 3 utility; a fixture skill
named `writing-python` seeds `category='knowledge'` + `rot_speed=slow`, and a
fixture `webapp-lint` seeds `utility` with no clock.

**Risk:** the flip is invisible today (T5's own drift-lock proves it) and becomes
load-bearing exactly when f7b lands.

---

## T6 — the checker selects by TRUTH, and only clocked rows are audited

**Files:** `tooling/selfheal/checker.py` ·
`tests/tooling/selfheal/test_checker.py`.

**Interface:** `_LIVE_ARTIFACTS` selects `category`; `ArtifactRow` gains
`category: str | None = None`; the queue branch becomes

```python
#: A1.1 — select by TRUTH, not by address. `is_home_skill` asked "does this
#: path start with a slash", which stops being the question the moment a
#: knowledge skill lives in the repo (f7b). C3 — and a row with NO clock is
#: off the freshness regime entirely: parts arrive clockless until f7b sets
#: each one's clock, and a command carries a passport whose CHECK is f10's.
def wants_passport_audit(row: ArtifactRow) -> bool:
    return (
        row.verified_at is None
        and row.kind == "skill"
        and row.category == "knowledge"
        and _ttl_days(row) is not None
    )
```

`is_home_skill` is no longer imported by `checker.py` (it stays the home lane's
own predicate).

**TDD steps**
1. RED — five cases, table-driven where possible:

```python
async def test_a_repo_knowledge_skill_is_queued_for_a_passport(
    selfheal_pool: asyncpg.Pool, store: SelfhealStore, tmp_path: Path
) -> None:
    await store.upsert_artifact(
        ArtifactSeed(
            path=".claude/skills/writing-python",
            world=World.DEV,
            kind=Kind.SKILL,
            category="knowledge",
            rot_speed=RotSpeed.SLOW,
        )
    )
    await _age_artifacts(selfheal_pool)

    summary = await run_checker(
        selfheal_pool, store, repo_root=tmp_path, run_id=1, today=TODAY
    )

    assert summary.findings == 1
    assert await selfheal_pool.fetchval(
        "SELECT repair_class FROM repairs ORDER BY id DESC LIMIT 1"
    ) == "passport_missing"


async def test_a_clockless_part_is_never_queued(...) -> None:
    # ArtifactSeed(path=".claude/skills/writing-python/testing.md",
    #              category="knowledge", rot_speed=None, parent_path=…)
    assert summary.findings == 0


async def test_a_command_row_with_a_passport_is_never_ttl_checked(...) -> None:
    # kind=COMMAND, verified_at=2026-01-01, rot_speed=None  → A5: the record
    # exists, the CHECK belongs to selfheal-f10.
    assert summary.findings == 0


async def test_a_utility_skill_is_not_queued(...) -> None:
    # the three doing-skills: their regime is A5 + f10, not the fact sheet
    assert summary.findings == 0


async def test_an_unpassported_home_knowledge_skill_is_still_queued(...) -> None:
    # no regression: docker-patterns / docker-networking-images are exactly
    # this shape today (2 of the 24 knowledge rows carry no passport)
    assert summary.findings == 1
```

2. Run → the repo-knowledge and command cases FAIL (`0 != 1`, `1 != 0`).
3. Implement; delete the now-unused import.
4. `uv run pytest tests/tooling/selfheal/test_checker.py` then the whole suite.
5. Commit: `"selfheal-f7a T6: the passport queue selects knowledge skills with a
   clock, not absolute paths"`

**DoD:** all five cases green; `grep -n is_home_skill tooling/selfheal/checker.py`
returns nothing; `tests/tooling/selfheal/engine/test_repair_queue.py::
test_is_home_skill_totality` still passes (the predicate keeps its other users).

**Risk:** the ONE behaviour change on today's live data is that the 3 passported
`utility` home rows could never be re-queued if their passport were cleared —
accepted and evidenced in the design (grill A7.4); their regime is A5 + f10.

---

## T7 — part precedence: a head answers only for its own `SKILL.md`

(The design deferred this to Plan as a named guard requirement — grill 6.)

**Files:** `tests/tooling/selfheal/test_checker.py`.

No production change is expected: `_artifact_text` already reads
`<dir>/SKILL.md` for a directory row, and a part row reads its own file. The
guard PINS that, so a later "helpful" edit that makes a head read its whole
subtree cannot pass.

**TDD steps**
1. Write the test (it should pass immediately — state that in the commit and
   prove the ASSERTION bites by temporarily making `_artifact_text` read the
   subtree and watching it fail; record both runs in the commit body):

```python
def test_a_head_scans_only_its_own_skill_md(tmp_path: Path) -> None:
    """A3.2 precedence: the part row wins; the head covers SKILL.md alone.

    Without this, a head with parts double-reports every part's stale citation
    and its clock fires for content that moved out of it.
    """
    _write(tmp_path, ".claude/skills/x/SKILL.md", "see tooling/selfheal/store.py\n")
    _write(tmp_path, ".claude/skills/x/part.md", "see libs/gone/away.py\n")

    head = scan_artifact(_row(".claude/skills/x"), tmp_path, TODAY)
    part = scan_artifact(_row(".claude/skills/x/part.md", artifact_id=2),
                         tmp_path, TODAY)

    assert head == (), "the head must not answer for a part's citation"
    assert [f.reason for f in part] == ["symbol_drift"]
    assert "libs/gone/away.py" in part[0].detail
```

2. `uv run pytest tests/tooling/selfheal/test_checker.py -k precedence`.
3. Commit: `"selfheal-f7a T7: pin part precedence — a head answers for SKILL.md
   only"`

**DoD:** the test is green, AND the commit body records the inverted run (head
reading the subtree ⇒ the test fails), so the guard is proven non-vacuous.

---

## T8 — the audit lane also carries repo knowledge passports

**Files:** `tooling/selfheal/engine/repair_queue.py` ·
`tooling/selfheal/engine/launchers.py` ·
`tooling/selfheal/engine/home_estate.py` (docstring + the launch call) ·
`tests/tooling/selfheal/engine/test_repair_queue.py` ·
`tests/tooling/selfheal/engine/test_home_estate_audit.py` ·
`tests/tooling/selfheal/engine/test_launchers.py`.

**Interface:**

```python
#: A1.3: a passport audit is READ-ONLY and its success is a DB stamp the
#: CONDUCTOR writes — a git-lane fixer has no DB rights (the C2 split), so a
#: repo knowledge skill's passport row is un-completable in the git lane. Its
#: CONTENT fixes stay there: those are commits, which the git lane does well.
_AUDIT_LANE_SQL = (
    "COALESCE(a.kind = 'skill' AND (a.path LIKE '/%' OR "
    "(a.category = 'knowledge' AND r.repair_class = ANY($2::text[]))), FALSE)"
)
```

`fetch_home_skill_repairs` passes `sorted(PASSPORT_CLASSES)` as `$2`; the git
lane read passes the same array to `NOT (...)`. `PASSPORT_CLASSES` moves to
`repair_queue.py` (or is imported from it) so ONE module owns the vocabulary —
`home_estate.is_passport_audit` keeps reading it, unchanged for every caller.

`build_passport_audit_launch` gains `repo_root: Path` and sets

```python
cwd=Path(artifact_path) if artifact_path.startswith("/") else repo_root / artifact_path
```

**TDD steps**
1. RED, in `test_repair_queue.py`:

```python
async def test_the_audit_lane_takes_a_repo_knowledge_passport_row(...) -> None:
    # artifact: .claude/skills/writing-python, category='knowledge'
    # repair: passport_missing, open
    home = await fetch_home_skill_repairs(pool, limit=10)
    assert [r.artifact_path for r in home] == [".claude/skills/writing-python"]
    assert await fetch_open_repairs(pool, limit=10) == []


async def test_a_repo_knowledge_content_fix_stays_in_the_git_lane(...) -> None:
    # same artifact, repair_class='skill_content_stale'
    assert [r.repair_id for r in await fetch_open_repairs(pool, limit=10)] == [rid]
    assert await fetch_home_skill_repairs(pool, limit=10) == []
```

   and in `test_launchers.py`:

```python
def test_a_repo_skill_audit_launches_inside_the_repo(tmp_path: Path) -> None:
    launch = build_passport_audit_launch(
        artifact_path=".claude/skills/writing-python",
        fact_sheet="…",
        limits=FROZEN_LIMITS,
        budget_usd=1.0,
        repo_root=tmp_path,
    )

    assert launch.cwd == tmp_path / ".claude/skills/writing-python"
    assert launch.cwd.is_absolute()
```

2. Run → FAIL (the row lands in the git lane; `TypeError` on `repo_root`).
3. Implement; thread `repo_root` from `HomeContext.config.repo_root`.
4. `uv run pytest tests/tooling/selfheal/` → green.
5. Commit: `"selfheal-f7a T8: repo knowledge passports ride the audit lane, with
   an absolute launch cwd"`

**DoD:** a repo knowledge `passport_missing` row is fetched by the audit lane and
NOT by the git lane; the reverse for `skill_content_stale`; a home row's routing
is byte-identical to today; the audit launch cwd is absolute for both worlds.

**Risk:** the queue predicate now takes a parameter. Both reads share ONE
fragment (the existing invariant) — a test asserts the two SQL strings are built
from the same constant, as today.

---

## T9 — the audit cap: 4 → 8 (owner 2026-08-18)

**Files:** `tooling/selfheal/engine/limits.py` ·
`tests/tooling/selfheal/engine/test_limits.py` ·
`tests/tooling/selfheal/engine/test_home_estate_audit.py:400`.

**TDD steps**
1. RED: change the drift-lock first —
   `assert FROZEN_LIMITS.home_skill_repairs_per_run == 8` → run → FAILS (`4 != 8`).
2. Implement: the field becomes `8`, and the comment gains the owner's line:

```python
# owner 2026-08-05: 4 (27 home dirs ≈ a 7-week round). owner 2026-08-18
# (selfheal-f7a): 4 -> 8 — per-part grain would push a full round past six
# months, which is the appearance of supervision. f7b re-counts the parts that
# still restate a volatile fact and tunes this to an eight-week round.
home_skill_repairs_per_run: int = 8
```

3. `test_home_estate_audit.py:400` — **AMENDED at Execute (this step as
   written was wrong).** Flipping `== 4` to `== 8` alone DEFANGS the test: it
   seeds a hardcoded 5 rows to prove "cap 4 bites, the 5th is not planned",
   and 5 rows cannot demonstrate a cap of 8 — `planned` is 5, so the bare
   flip goes red, and forcing it green would leave a test that proves
   nothing. DERIVE the row count from the cap instead
   (`for n in range(cap + 1)`, `planned == cap == 8`, `done == cap`), which
   keeps the promise and survives the next cap change.
4. `uv run pytest tests/tooling/selfheal/engine/` → green.
5. Commit: `"selfheal-f7a T9: audit cap 4 -> 8 (owner 2026-08-18)"`

**DoD:** both assertions read 8; the `$8` budget is UNTOUCHED — **settled by the
owner 2026-08-18: «оставь как есть 8 долларов сейчас»**. So the money, not the
count, is the real ceiling from now on: at ~$1.5 per audit about five run per
Saturday and the rest are honestly counted as `skipped` with
`home_lane_budget_stop`. Say that in the commit body; do NOT re-raise it as a
findings row — it is decided.

**Risk:** the interaction above is the only one; it degrades safely (fewer
audits, honestly counted as `skipped` with `home_lane_budget_stop`).

---

## T10 — a command row may carry a passport

**Files:** `tooling/selfheal/seed_estate.py` ·
`tests/tooling/selfheal/test_seed_estate.py`.

`_repo_seed` already accepts everything needed; the command loop simply stops
dropping the two fields, and the seeder preserves any stamp through
`_UPSERT_ARTIFACT`'s COALESCE (invariant 1). The visible change is therefore a
TEST that pins the promise, plus the seeder's ability to carry a stamp supplied
by the migration script (T18).

**TDD steps**
1. RED:

```python
async def test_a_command_passport_survives_the_weekly_refresh(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """A5: f7b's three migrated tools keep the passports they hold today.

    The estate refresh runs at every run start and knows no passport but the
    ones it hardcodes — so the COALESCE in _UPSERT_ARTIFACT is what makes a
    command's stamp survive. The CHECK that fills it is selfheal-f10's.
    """
    repo, home = _fixture_tree(tmp_path)
    await run_selfheal_migrations(selfheal_pool)
    await seed_estate(selfheal_pool, repo_root=repo, home=home)
    await selfheal_pool.execute(
        "UPDATE artifacts SET verified_at = $1, verified_version = $2, "
        "rot_speed = 'slow' WHERE path = '.claude/commands/audit.md'",
        datetime(2026, 8, 4, tzinfo=UTC),
        "language-agnostic — no version-bearing claims",
    )

    await seed_estate(selfheal_pool, repo_root=repo, home=home)

    row = await selfheal_pool.fetchrow(
        "SELECT verified_at, rot_speed FROM artifacts "
        "WHERE path = '.claude/commands/audit.md' AND invalid_at IS NULL"
    )
    assert row["verified_at"] is not None
    assert row["rot_speed"] == "slow"
```

2. Run → this may PASS for `verified_at` and FAIL for `rot_speed`
   (`rot_speed = EXCLUDED.rot_speed` is a bare overwrite). That failure is the
   point: the clock is as much of the passport as the date.
3. Implement: `rot_speed = COALESCE(EXCLUDED.rot_speed, artifacts.rot_speed)`
   in `_UPSERT_ARTIFACT`, with a comment tying it to the passport pair above it.
4. Whole selfheal suite → green (`test_rot_overrides_applied` still passes: the
   seeder always CARRIES a rot_speed for home skills, and a carried value wins).
5. Commit: `"selfheal-f7a T10: a command keeps its passport and its clock across
   the weekly refresh"`

**DoD:** a stamped command row survives two refreshes with both fields; the
checker still files nothing about it (T6's clock rule + `_ttl_days` — assert it
in the same test file).

**Risk:** COALESCE on `rot_speed` means a deliberate CLEARING of a clock now
needs an explicit UPDATE. That is the same contract the passport already has, and
it is what protects a part's f7b-assigned clock from the next refresh.

---

## T11 — harvest the four probe banks (80 questions)

**Files (new):** `tooling/skills/__init__.py` ·
`tooling/skills/trigger_bank/README.md` ·
`tooling/skills/trigger_bank/banks/{docker-patterns,redis-patterns,
python-layered-architecture,dry}.json` ·
`tooling/skills/trigger_bank/retired.json` ·
`tests/tooling/skills/test_trigger_bank_data.py`.

Copy VERBATIM (the questions are the asset; nothing is rewritten):

```
~/.claude/skills/docker-patterns-workspace/trigger-eval.json
~/.claude/skills/redis-patterns-workspace/trigger-eval.json
~/.claude/skills/python-layered-architecture-workspace/trigger-eval.json
/root/clinic-bot/others/dry-skill-workspace/trigger-eval.json
```

`README.md` records provenance (where each came from, that three sat in
D11-slated dirs and one in gitignored `others/`, and the date they were rescued).

`retired.json` is the ONE source of truth grill 7 demands — empty of retirements
today, shaped for f7b:

```json
{
  "version": 1,
  "comment": "f7b fills `retired`: one row per skill that stops existing as its own directory. Read by the guard AND the runner — never copied.",
  "retired": []
}
```

with the row shape documented in the README:
`{"name": "postgres-patterns", "group": "writing-python", "triggers": ["asyncpg", "…"]}`.

**TDD steps**
1. RED:

```python
def test_every_bank_is_a_list_of_question_rows() -> None:
    banks = sorted((_BANK_DIR).glob("*.json"))

    assert [b.stem for b in banks] == [
        "docker-patterns", "dry", "python-layered-architecture", "redis-patterns",
    ]
    total = 0
    for bank in banks:
        rows = json.loads(bank.read_text(encoding="utf-8"))
        assert len(rows) == 20, f"{bank.name}: banks are 20 questions each"
        for row in rows:
            assert set(row) == {"query", "should_trigger"}
            assert isinstance(row["query"], str) and row["query"].strip()
            assert isinstance(row["should_trigger"], bool)
        total += len(rows)
    assert total == 80


def test_the_retirement_map_is_the_single_source_of_names() -> None:
    data = json.loads((_BANK_DIR.parent / "retired.json").read_text("utf-8"))

    assert data["version"] == 1
    assert isinstance(data["retired"], list)
    for row in data["retired"]:
        assert set(row) >= {"name", "group", "triggers"}
        assert row["triggers"], f"{row['name']}: a retirement with no triggers"
```

2. Run → FAILS (no such directory).
3. Copy the files, write the README and `retired.json`.
4. Commit: `"selfheal-f7a T11: harvest 80 trigger probes out of deletion-candidate
   space"`

**DoD:** 80 questions in git, byte-identical to the originals
(`diff <(jq -S . src) <(jq -S . dst)` for each — record the four diffs as empty
in the commit body); `retired.json` exists and is read by nothing else than the
runner and T16's guard.

**Risk:** none — pure copy. The originals stay where they are until f7b B6
deletes them, so the harvest is verifiable against the source until then.

---

## T12 — the trigger runner

**Files (new):** `tooling/skills/trigger_bank/runner.py` ·
`tests/tooling/skills/test_trigger_runner.py`.

**Interfaces:**

```python
@dataclass(frozen=True, slots=True)
class BankQuestion:
    query: str
    should_trigger: bool
    #: The skill this bank belongs to — the answer we are scoring against.
    target: str


@dataclass(frozen=True, slots=True)
class Answer:
    question: BankQuestion
    #: Every skill the session opened, in order. Empty = it opened none.
    opened: tuple[str, ...]
    model: str

    @property
    def correct(self) -> bool:
        hit = self.question.target in self.opened
        return hit is self.question.should_trigger


def skills_opened(stream: Iterable[str]) -> tuple[str, ...]:
    """Which skills a `claude -p --output-format stream-json` run opened.

    Read from the COMPLETE `assistant` events: `content_block_start` carries the
    tool name but an EMPTY input (the arguments stream in as
    `input_json_delta`), so the skill's own name is only there at the end.
    Probed live 2026-08-18.
    """


def build_harness(skills_dir: Path, workdir: Path) -> Path:
    """A throwaway project whose ONLY customization is the skills directory.

    Measured 2026-08-18: asked a bank-shaped question inside this repo, the
    session read `docs/development/handoff/` and followed the dev-cycle spine
    instead of answering — CLAUDE.md and the SessionStart hooks win the first
    turn, so a bank run inside the repo measures the process spine, not skill
    routing. The harness has no CLAUDE.md, no hooks, no commands and no rules.
    """
```

CLI: `uv run python -m tooling.skills.trigger_bank.runner --skills-dir <dir>
--model <name> --out <path.jsonl> [--limit N] [--workers 4]`, appending ONE JSON
object per question so a crash resumes instead of restarting (80 × 3 sessions is
the phase's only paid work).

**TDD steps**
1. **VERIFY HOOK (before writing the parser).** Run ONE live question through
   the harness with `--model haiku` and print the raw `tool_use` blocks:
   confirm the Skill call's shape (expected `name="Skill"`,
   `input={"skill": "<name>"}`). If the key differs, the parser follows the
   observed shape and the docstring records it. Nothing else in this task starts
   until that output is pasted into the commit body.
2. RED — pure-function tests over CAPTURED stream lines (no model in the suite):

```python
def test_skills_opened_reads_the_completed_assistant_event() -> None:
    stream = [
        json.dumps({"type": "system", "subtype": "init", "skills": ["a", "b"]}),
        json.dumps({"type": "stream_event", "event": {
            "type": "content_block_start",
            "content_block": {"type": "tool_use", "name": "Skill", "input": {}}}}),
        json.dumps({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Skill",
             "input": {"skill": "postgres-patterns"}}]}}),
    ]

    assert skills_opened(stream) == ("postgres-patterns",)


def test_a_run_that_opened_nothing_scores_a_negative_correctly() -> None:
    answer = Answer(
        question=BankQuestion("what time is it", should_trigger=False,
                              target="dry"),
        opened=(),
        model="haiku",
    )

    assert answer.correct is True


def test_a_malformed_line_is_skipped_not_fatal() -> None:
    assert skills_opened(["not json", ""]) == ()


def test_the_harness_exposes_only_the_skills_directory(tmp_path: Path) -> None:
    skills = tmp_path / "skills"
    (skills / "x").mkdir(parents=True)
    (skills / "x" / "SKILL.md").write_text("---\nname: x\n---\n", encoding="utf-8")

    project = build_harness(skills, tmp_path / "harness")

    assert (project / ".claude" / "skills" / "x" / "SKILL.md").is_file()
    assert not (project / "CLAUDE.md").exists()
    assert not (project / ".claude" / "hooks").exists()
    assert not (project / ".claude" / "settings.json").exists()
```

3. Run → FAILS (module missing).
4. Implement. Subprocess handling mirrors `engine/claude_proc.py`'s contract
   (explicit timeout, `env` without `CLAUDECODE`, non-zero exit recorded as an
   answer with `opened=()` and an `error` field — never silently dropped).
5. `uv run pytest tests/tooling/skills/` → green; `/lint` clean.
6. Commit: `"selfheal-f7a T12: the trigger runner — an isolated harness, scored
   against the bank"`

**DoD:** the four unit tests green; `--limit 2 --model haiku` against the live
home skills dir produces a 2-line JSONL with real `opened` values (paste it into
the commit body); the suite never spawns `claude`.

**Risk:** the CLI's stream shape can change under us — that is why the parser is
one small pure function over lines, tested from captured fixtures, and why step 1
re-probes reality before it is written.

---

## T13 — the baseline: 80 questions × 3 models

**Files:** `tooling/skills/trigger_bank/baseline/{haiku,sonnet,opus}.jsonl` +
`baseline/README.md` (the numbers, the date, the harness commit sha).

This is the phase's ONE paid task. It draws on the shared Max 20x rate limit
(`claude-budget.md`), so it runs OUTSIDE the owner's working hours, as the design
directs (grill 8).

**Steps**
1. `uv run python -m tooling.skills.trigger_bank.runner --skills-dir
   ~/.claude/skills --model haiku --out …/baseline/haiku.jsonl --workers 4`
   (run in the background; the JSONL is append-only, so a stall is resumable).
2. Same for `sonnet`, then `claude-opus-5`.
3. Write `baseline/README.md`: per model — questions, hits, misses, accuracy,
   wall time, the date, and the harness's commit sha. State plainly that this
   measures TODAY's 27-skill estate; f7b's DoD 3 compares against it on the same
   three models with the same harness.
4. Commit: `"selfheal-f7a T13: the pre-move trigger baseline, three models"`

**DoD:** three JSONL files, 80 lines each, no line missing `opened`; a README
whose accuracy numbers are reproducible from the JSONL by
`jq -s 'map(select(.correct)) | length'`.

**Risk:** rate-limit exhaustion mid-run would stall the bot's Claude surfaces.
Mitigations: `--workers 4`, off-hours, append-only output, and — if a run trips a
limit — stop, record what was collected, and note the gap in the README rather
than re-running blindly. A partial baseline that says so is worth more than a
complete one nobody can trust.

---

## T14 — the size guard's positive control (repo-wide, parts included)

**Files:** `tests/test_skill_size_drift.py`.

The guard already walks `.claude/skills` and `.claude/commands` through
`iter_repo_files` (git's own file list), so nested parts ARE covered. What is
missing is the proof — nothing asserts the enumeration reaches a subdirectory,
so a future narrowing would pass silently.

**TDD steps**
1. Add:

```python
def test_the_size_walk_reaches_nested_parts() -> None:
    """Positive control: the cap is repo-wide, parts included.

    f7b lands ~37,000 lines of skill content as nested parts; a walk that only
    saw `*/SKILL.md` would go green over every one of them.
    """
    walked = {str(p) for p in iter_repo_files(suffix=".md", under=".claude/skills")}

    assert ".claude/skills/dry/cards-libs.md" in walked
    assert ".claude/skills/harden-skill/spec-template.md" in walked
    assert sum("/" in p.removeprefix(".claude/skills/") for p in walked) >= 27
```

2. Run → PASSES (it is a control, not a fix). Prove it bites: temporarily change
   `under=".claude/skills"` to a `*/SKILL.md` glob in a scratch copy and record
   the failure in the commit body.
3. Also extend the docstring of `test_skill_and_command_files_within_house_cap`
   with the A4.1 sentence: the cap covers the repo only, by construction —
   `iter_repo_files` is git's list — and that is why f7b splits BEFORE it moves.
4. Commit: `"selfheal-f7a T14: prove the size cap really walks the parts"`

**DoD:** the control is green and its inverted form was seen red.

---

## T15 — the link guard learns anchors

**Files:** `tests/test_skill_size_drift.py`.

Today's `md_link = re.compile(r"\]\(([^)#`\s]+\.md)\)")` matches only
anchor-less links — a `](testing.md#fixtures)` link is not checked at all
(measured: 0 such links exist today, so f7b would create the first ones
unguarded).

**TDD steps**
1. RED — a fixture-driven positive control plus the live sweep:

```python
_MD_LINK = re.compile(r"\]\(([^)`\s]+\.md)(#[^)`\s]+)?\)")


def _broken_links(root: Path) -> list[str]:
    """Every dead relative link under `root`, anchors included."""


def test_anchor_links_resolve_to_a_real_heading(tmp_path: Path) -> None:
    # RED FIXTURE — no anchored link exists in the tree today, so without this
    # the guard would be vacuously green forever (C11).
    (tmp_path / "SKILL.md").write_text(
        "[ok](part.md#the-fixtures)\n[bad](part.md#gone)\n", encoding="utf-8"
    )
    (tmp_path / "part.md").write_text("## The fixtures\n", encoding="utf-8")

    broken = _broken_links(tmp_path)

    assert broken == ["SKILL.md: part.md#gone"]


def test_repo_skill_links_resolve_including_anchors() -> None:
    assert _broken_links(_REPO_ROOT / ".claude/skills") == []
```

   Anchor matching follows the GitHub slug rule the repo's own headings use:
   lowercase, spaces → `-`, punctuation dropped. State the rule in the helper's
   docstring — MkDocs' `anchors` validation is the design's cited checklist
   (A4.2) and this is its local equivalent.
2. Run → the fixture test FAILS (the current regex never sees the anchor).
3. Implement `_broken_links` and repoint the existing
   `test_skill_relative_md_links_resolve` at it (keeping its name and message).
4. `uv run pytest tests/test_skill_size_drift.py` → green.
5. Commit: `"selfheal-f7a T15: the link guard checks the anchor, not just the file"`

**DoD:** a missing heading is caught in the fixture; the live tree is clean; a
link to a file that does not exist is still caught (the old promise is kept).

---

## T16 — the description-union guard

**Files:** `tests/test_skill_size_drift.py` (or a sibling
`tests/test_skill_descriptions.py` if the file nears its own 250-line cap — check
before writing) · reads `tooling/skills/trigger_bank/retired.json` from T11.

**TDD steps**
1. RED — the check as a pure function over a manifest + a skills root, so the
   positive control can drive it with a fixture (C11 / grill 7):

```python
def _missing_triggers(retired: list[dict[str, object]], skills: Path) -> list[str]:
    """Retired names/phrases that no group description carries any more."""


def test_a_retired_skill_whose_phrases_vanished_is_caught(tmp_path: Path) -> None:
    # RED FIXTURE — `retired` is empty until f7b, so the live assertion below
    # is vacuous by construction and this control is what proves the guard.
    group = tmp_path / "writing-python"
    group.mkdir()
    (group / "SKILL.md").write_text(
        "---\nname: writing-python\ndescription: async patterns and idioms\n---\n",
        encoding="utf-8",
    )
    retired = [
        {"name": "postgres-patterns", "group": "writing-python",
         "triggers": ["asyncpg", "migrations"]},
    ]

    missing = _missing_triggers(retired, tmp_path)

    assert missing == [
        "writing-python: postgres-patterns — missing 'asyncpg', 'migrations'",
    ]


def test_every_retired_skill_is_still_reachable_by_description() -> None:
    """Silent trigger loss is the failure nothing else detects (A4.3)."""
    retired = json.loads(
        (_REPO_ROOT / "tooling/skills/trigger_bank/retired.json")
        .read_text(encoding="utf-8")
    )["retired"]

    assert _missing_triggers(retired, _REPO_ROOT / ".claude/skills") == []
```

2. Run → the fixture test FAILS (no such function).
3. Implement: read each group's frontmatter `description`, case-insensitive
   substring match for the retired NAME and every trigger phrase.
4. Commit: `"selfheal-f7a T16: the description-union guard, fed by one
   retirement map"`

**DoD:** the fixture control fails on a stripped description and passes when the
phrases are present; the live assertion is green and reads its names from
`retired.json` — `grep -rn "postgres-patterns" tests/` shows the name only inside
the FIXTURE, never as a hardcoded list the guard trusts.

---

## T17 — A6: settle the flag collision (the hook half already shipped)

**Files:** `tests/test_skill_size_drift.py` (a docstring only).

**The hook half of A6 is DONE — do not redo it.** The owner ordered
`skill-eval.sh` removed outright during the Plan session and authorised the
`settings.json` edit himself; it landed in commit `08e164188` with the script,
`battery-info.sh`, the manifest row and the spec's battery row gone,
`battery-c.sh` scenario 13f repointed, the config manifest re-stamped
(`sha256sum -c` clean, 31 files), `battery-c: ALL PASS` and
`uv run pytest tests/` → 9979 passed. Journaled as repair 1210. §C10 carries the
reasoning. **Verify before starting** (one command, five seconds):
`test ! -e .claude/hooks/skill-eval.sh && grep -c UserPromptSubmit
.claude/settings.json` → the file is absent and the count is 0.

**What is left:** the OTHER half of A6 — the `disable-model-invocation` collision
(§C12). `test_no_model_invocation_flags` has an empty allowlist and refuses the
flag anywhere under `.claude/skills`, while its own comment invites "a deliberate
user-only skill gets an entry WITH an owner note". f7b's decision 5 dissolves the
collision — every doing-skill becomes a COMMAND, and a command is invoked by
name, so no skill will ever need the flag. The plan's job is to record that
answer where the next reader meets the question.

**Steps**
1. Extend `test_no_model_invocation_flags`' docstring with the settled answer and
   its source (f7b decision 5), so the allowlist's emptiness reads as a decision
   rather than an oversight.
2. `uv run pytest tests/test_skill_size_drift.py` → green (nothing behavioural
   changed; this is documentation inside a live guard).
3. Commit: `"selfheal-f7a T17: the invocation-flag allowlist stays empty — the
   settled reason, in the guard itself"`

**DoD:** the docstring names f7b decision 5 and the allowlist is still
`frozenset()`; the verification command above confirms the hook half is gone.

**Risk:** none — a docstring inside a passing guard. Rollback is `git revert`.

---

## T18 — the passport migration script (A1.4)

**Files (new):** `tooling/selfheal/migrate_passports.py` ·
`tests/tooling/selfheal/test_migrate_passports.py`.

**Interface:**

```python
@dataclass(frozen=True, slots=True)
class Move:
    """One old registry row and the part(s) that inherit it (f7b-time DATA)."""

    old_path: str
    new_paths: tuple[str, ...]
    #: With several targets the stamp follows the DOMINANT source, named here.
    dominant: str | None = None


@dataclass(frozen=True, slots=True)
class MigrationReport:
    stamped: int
    invalidated: int
    repairs_repointed: int
    #: Non-terminal repairs whose prescription TEXT still names the old path —
    #: reported, never rewritten: that wording is f7b's data, not this script's.
    repairs_needing_text_review: tuple[int, ...]


async def migrate_passports(
    pool: asyncpg.Pool, moves: Sequence[Move], *, dry_run: bool = True
) -> MigrationReport:
```

CLI: `uv run python -m tooling.selfheal.migrate_passports --mapping <file.json>
[--apply]` — **dry-run is the default**; `--apply` is required to write.

Per move, in ONE transaction: carry `verified_version` / `verified_at` /
`rot_speed` onto each new row (the dominant source's for a many-to-one),
`invalid_at = now()` on the old row **at move time** (waiting for two
mark-and-sweep Saturdays would leave a fortnight of TTL clocks firing audits at
deleted directories), and `UPDATE repairs SET artifact_id = <new> WHERE
artifact_id = <old> AND status <> 'closed'`.

**TDD steps**
1. RED, using a SYNTHETIC mapping against a copy of the live registry shape
   (grill 2: the real mapping is f7b-time data and does not exist yet):

```python
async def test_a_move_carries_the_passport_and_retires_the_old_row(...) -> None:
    # arrange: an artifact at /home/x with a passport + rot_speed, and a live
    # `skill_content_stale` repair pointing at it (repair 1202's shape)
    moves = [Move("/home/x", (".claude/skills/g/x.md",))]

    report = await migrate_passports(pool, moves, dry_run=False)

    assert report.stamped == 1 and report.invalidated == 1
    assert report.repairs_repointed == 1
    new = await pool.fetchrow("SELECT verified_at, rot_speed, invalid_at "
                              "FROM artifacts WHERE path = $1", ".claude/skills/g/x.md")
    assert new["verified_at"] is not None and new["invalid_at"] is None
    assert await pool.fetchval("SELECT invalid_at FROM artifacts WHERE path='/home/x'")


async def test_a_dry_run_writes_nothing(...) -> None:
    retired = "SELECT count(*) FROM artifacts WHERE invalid_at IS NOT NULL"
    before = await pool.fetchval(retired)

    await migrate_passports(pool, [...])  # dry_run=True is the default

    assert await pool.fetchval(retired) == before


async def test_many_to_one_follows_the_dominant_source(...) -> None: ...
async def test_a_prescription_still_naming_the_old_path_is_reported(...) -> None:
    assert report.repairs_needing_text_review == (rid,)
async def test_a_closed_repair_is_left_alone(...) -> None: ...
async def test_an_unknown_old_path_raises_instead_of_silently_skipping(...) -> None:
    with pytest.raises(ValueError, match="no live artifact"):
        ...
```

2. Run → FAILS (module missing).
3. Implement.
4. REHEARSAL against a COPY of the live registry (the design's "tested against a
   copy of the live registry"): `createdb selfheal_rehearsal &&
   pg_dump selfheal | psql -d selfheal_rehearsal`, run the CLI with a synthetic
   mapping of two real rows (`/root/.claude/skills/postgres-patterns` among
   them, so repair 1202 is exercised), paste the report into the commit body,
   then `dropdb selfheal_rehearsal`. The live `selfheal` DB is NOT touched.
5. Commit: `"selfheal-f7a T18: the passport migration script, mapping-as-input,
   rehearsed on a registry copy"`

**DoD:** six tests green; the rehearsal report shows `stamped=2 invalidated=2
repairs_repointed=1 repairs_needing_text_review=(1202,)`; the live DB is
byte-unchanged (`psql -d selfheal -c "SELECT count(*) FROM artifacts WHERE
invalid_at IS NOT NULL"` before and after are equal — record both).

**Risk:** the highest-blast task in the phase. Mitigations: dry-run default,
one transaction per move, a rehearsal DB, and the explicit refusal on an unknown
path (a silent skip is how a passport would be lost without anyone noticing).

---

## T19 — knowledge-sync: the shipped-state spec

**Files:** `docs/system/tooling/selfheal.md`.

Invoke `harden-skill`'s `spec-template.md` — Read it IN FULL and run its
self-review gate (the process-route's knowledge-sync gate; a bare "sync the docs"
step is a placeholder). Sections to bring to the shipped code:

1. «The database — six tables» intro — migration `009_artifact_parts.sql` joins
   the list.
2. `artifacts` column table — a `parent_id` row ("the part → head owner
   reference; the cascade lives in `seed_estate.sweep_vanished`, never in the
   FK") and a sentence on the part grain (139 rows today, clockless by default).
3. `rot_speed`/`rot_ttl_days` row — add the C3 rule: no clock ⇒ off the
   freshness regime (no TTL finding AND no passport audit).
4. «The home lane» — retitle its «Which rows» paragraph: the audit lane is no
   longer address-based. State the new predicate, that a repo knowledge skill's
   PASSPORT rows ride the audit lane while its CONTENT fixes stay in the git
   lane, and why (the C2 split: a git-lane fixer has no DB rights). **The
   current sentence "Repo skills (`.claude/skills/*`) stay in the git lane:
   their truth is our own transcripts, not vendor docs" becomes false with T8
   and must be rewritten, not left standing.**
5. «Caps» — 8 per run (owner 2026-08-18), with the budget interaction from T9.
6. «Files» footer — `tooling/skills/trigger_bank/` (the bank, the runner, the
   baseline) and `tooling/selfheal/migrate_passports.py`.
7. Repair classes list — unchanged (no new class ships here); say so rather than
   inventing one.

**DoD:** every symbol the spec cites exists (`grep` each), the spec's own
self-check gate passes, and no sentence describes pre-f7a behaviour.

**Commit:** `"selfheal-f7a T19: sync the selfheal spec to the shipped custody
tooling"`

---

## T20 — journal, full suite, close

**Steps**
1. `uv run pytest tests/` — the canonical command, full tree. Paste the tail
   (counts + wall time) into the commit body.
2. `/lint` — ruff + mypy over everything the phase changed; fix every finding.
   `tests/` mypy total must still be ≤ 24 (`test_tests_dir_mypy_errors_do_not_grow`).
3. Journal what the phase noticed but did not fix (one row each, via
   `tooling.selfheal.journal`):
   - the design's 191-part figure vs the measured 139 (`--trigger doc-drift
     --artifact docs/development/plans/2026-08-18-selfheal-f7a-custody-tooling-design.md`);
   - `home_skill_budget_usd` ($8) now binds before the raised count cap (T9);
   - `artifacts.has_probe_bank` has no writer even though four banks are now in
     the repo.
4. Re-run `uv run python -m tooling.dry.probe.reuse_probe … --area tooling` if
   any new component name appeared beyond the plan's list; otherwise state that
   the §1 ledger still holds.
5. Commit: `"selfheal-f7a T20: full suite green, phase observations journaled"`

**DoD:** `uv run pytest tests/` green with no new xfail/skip; `/lint` clean;
three journal rows exist (`psql -d selfheal -c "SELECT id, repair_class FROM
repairs ORDER BY id DESC LIMIT 3"`).

---

# 7. Spec-coverage map

| Design requirement | Task(s) |
|---|---|
| A1.1 select by truth, not address | T6 |
| A1.2 repo skills get a knowledge category | T5 |
| A1.3 the audit runs for repo knowledge skills, conductor stamps | T8 |
| A1.4 passport migration script, mapping-as-input | T18 |
| A1 cadence 4 → 8 | T9 |
| A2.1 harvest the four banks | T11 |
| A2.2 extend to groups + retired names | T11 (`retired.json` shape; f7b fills it) |
| A2.3 build-or-bend → BUILD | T12 (decision in §C8) |
| A2.4 keep the majority mechanical | T14 · T15 · T16 (they ARE the mechanical half) |
| A2.5 per-model baseline | T13 |
| A3.1 register every part file | T3 |
| A3.2 `parent_id`, cascade, orphan, precedence | T1 · T2 · T4 · T7 |
| A3.3 a clock per part | T3 (the field) · T10 (the refresh preserves it) |
| A3.4 clockless parts are recordable | T3 · T6 (§C3) |
| A4.1 size cap, repo-wide | T14 |
| A4.2 link guard with anchors | T15 |
| A4.3 description-union guard | T16 |
| A5 a command row may carry a passport (the CHECK is f10's) | T10 · T6 |
| A6 the hook echo | DONE at Plan, commit `08e164188` (owner's word — §C10) |
| A6 the flag collision | T17 |
| A7.6 part-precedence guard (deferred to Plan) | T7 |
| A7.7 retired names from one source of truth | T11 · T16 |
| DoD 1 repo knowledge skill gets a passport + clock, checker queues it | T5 · T6 |
| DoD 2 every part registered, `parent_id`, own clock, precedence | T1–T4 · T7 |
| DoD 3 bank + runner + baseline | T11 · T12 · T13 |
| DoD 4 three guards green | T14 · T15 · T16 |
| DoD 5 command passport recorded | T10 |
| DoD 6 A6 settled | `08e164188` (hook) + T17 (flag) |
| DoD 7 migration script tested against a registry copy | T18 |
| (process) knowledge-sync | T19 |
| (process) journal + full suite | T20 |

No orphan requirement; no orphan task.

---

## 8. Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design decision has a task (§7's map, no
  orphans both ways) and the vocabulary matches the code and the design:
  `passport`, `clock`, `part`, `head`, `audit lane`, `git lane`, `door`,
  `invalid_at`, `newborn grace`. Terms this plan INTRODUCES are defined where
  they first appear (`parent_path`, `retirement map`, `harness`).
- [x] SELF-CONSISTENCY: PASS — all three sub-questions answered. (a) Every
  §2 invariant maps to a named step: passport-COALESCE → T10 step 3;
  never-DELETE → T4's `invalid_at` cascade; refresh-never-touches-doors → the
  existing `test_refresh_can_leave_the_breaker_alone`, which T3's fixture-count
  change must keep green (named in T3 step 4); no-clock-⇒-off-the-regime → T6's
  `wants_passport_audit`; `settings.json` opened once on the owner's word and
  never by a task → §C10 + T17's verification command; a hook change re-stamps
  the config manifest → done in `08e164188` (`sha256sum -c` clean). (b) The one
  snippet that iterates a tracked
  SET is `_part_seeds`' call sites, and the full set is THREE skill loops, not
  the two the first draft assumed — the prod loop was found by re-reading
  `enumerate_estate` against itself and is now an explicit exclusion with its
  own fixture test (§C15, T3). (c) Every number was recomputed rather than
  eyeballed: 139 parts (112+27, from the script in §C5, which also explains the
  design's 191 as 139+79 workspace files), 80 questions (4 banks × 20, read from
  the files), 20,241 hook characters (piped through `wc -c`), 8 audits × ~$1.5 >
  the $8 budget (T9's flagged interaction).
- [x] COMPLETENESS: PASS — §7 covers all seven DoD items, every A-section
  (A1.1–A6) and both grill deferrals (A7.6 → T7, A7.7 → T11+T16). Every branch
  has a test: knowledge/utility/process (T5), queued/not-queued × home/repo/
  command/clockless (T6), head/part scan (T7), audit/git lane (T8), stamped/
  dry-run/many-to-one/closed-row/unknown-path (T18). §3 closes fifteen
  ambiguities; nothing is left open.
- [x] GRANULARITY: PASS — twenty tasks, each one commit, each independently
  reviewable and rejectable: the largest (T12) is one module plus four unit
  tests; the smallest (T9) is two constants and a comment. No task defers work
  to a later "wire it up" step, and no task body carries a placeholder — every
  step names a file, a command or an assertion. The only `…` in the document are
  inside illustrative test bodies whose ARRANGE block is described in the
  comment above them (T18's five sketches), and each of those names its fixture
  shape in words.
- [x] DEPENDENCY: PASS — the graph is topological (T1→T2→T3→{T4, T18, T5→T6→
  {T7, T8, T10}}; T11→{T12→T13, T16}). Only T9 and T11 are `[P]` and neither
  shares a file with anything. The first draft's four parallel guard tasks were
  demoted to a SERIAL chain: T14–T17 all edit
  `tests/test_skill_size_drift.py`. T5 was moved under T3 because its drift-lock
  reads `parent_path`. No DI container is resolved anywhere in this phase, so the
  eager-constructor clause does not apply. The migration is single-deploy (an
  additive nullable column — no rename, no drop).
- [x] TESTABILITY: PASS — every task names its test file, the exact `uv run
  pytest` invocation, the expected failure text and an observable DoD with
  concrete values (139 seeds, 80 lines,
  `stamped=2 invalidated=2 repairs_repointed=1`). Each test pins the
  REQUIREMENT, not the implementation: T7 asserts what a head may report, not
  how `_artifact_text` finds it.
- [x] CONTINUITY-WIRING: PASS — the phase's one queue/lease predicate is the
  audit-lane SQL (T8). Its tests run against the REAL substrate (the
  `selfheal_pool` fixture: a freshly migrated Postgres), asserting through
  `fetch_home_skill_repairs` / `fetch_open_repairs` rather than a mocked row —
  which is the only way a predicate bug shows. Same for T18 (a real transaction)
  and T4 (a real two-pass sweep). The only mocked boundary in the whole plan is
  the `claude` subprocess in T12, and its parser is tested from CAPTURED live
  output, not invented lines.
- [x] FRESH-EXECUTOR: PASS — §1 gives the architecture, the eight read-first
  files, the measured baseline and the skill audit; every task carries exact
  paths, signatures, test bodies and commands. The two facts an executor could
  not derive is handled as an explicit probe step: the `Skill` tool-call key
  (T12 step 1). A6's hook half is no longer a task at all — it shipped during
  Plan on the owner's word, and T17 opens with the command that verifies it.
- [x] SAFETY: PASS — rollbacks stated per task: T1 `DROP COLUMN` + the tracking
  row; T2–T10 plain `git revert` (no data written outside tests); T13 delete the
  JSONL and re-run; T17 `git revert` + re-stamp the config sha; T18 is the one
  risky task and carries dry-run-by-default, a per-move transaction, a
  REHEARSAL on a `pg_dump` copy, `dropdb` after, and a before/after count of the
  live registry. The irreversible action in the phase — running the migration
  against the live `selfheal` DB — happens only through the normal
  `run_selfheal_migrations` path at the next run, and is additive.
- [x] RELOCATIONS: N/A — this phase MOVES and RENAMES nothing; f7b does. T11
  COPIES four bank files and leaves the originals in place until f7b B6 deletes
  them, so no path anywhere needs repointing. (Verified: `git status` shows only
  additions in the plan's file list.)
- [x] OBSERVABILITY: PASS — §2 names the event for every new path with its
  correlating id: `estate_parts_registered(count=…)`,
  `artifact_parts_orphaned(head=…, parts=…)`,
  `passport_migration_repointed(rows=…, moves=…)`,
  `trigger_bank_scored(model=…, hits=…, total=…)`, plus the existing
  `passport_audit_queued(run_id=…, path=…)` which now fires for repo knowledge
  skills and `estate_artifacts_retired(paths=…)` which now covers cascaded
  parts. All INFO, all kwargs, no f-strings, each reconstructable from a
  Saturday's log alone.
- [x] ERROR-SURFACING: PASS — every tool here runs OUTSIDE the bot process, so
  the Telegram-topic clause resolves to its stated alternative: each CLI logs at
  the handling site and exits non-zero. T18 raises `ValueError` on an unknown
  path rather than skipping (a silent skip is how a passport disappears
  unnoticed); T12 records a failed session as an answer carrying its `error`
  rather than dropping the question; T17's hook keeps `exit 0` because a
  non-zero UserPromptSubmit hook breaks every prompt. No user is waiting on any
  of these paths, so no bilingual fallback applies.
- [x] GROUND-TRUTH: PASS — §4's ledger is filled for all five external surfaces,
  each proven this session: the CLI stream shape and the `system/init` skills
  array (live run, JSONL captured), `--bare`/`--safe-mode` semantics
  (`claude --help`), the nullable-self-FK behaviour (`postgres-patterns`
  CRITICAL 2/4 plus migrations 006/008 as in-repo precedent), the jsonb codec
  (`conftest._init_conn`), pytest-asyncio auto mode (`pyproject.toml`). Every
  internal fact a task depends on was read from the code with its site named:
  `checker.py::run_checker`'s passport branch and `_ttl_days` (:157–163),
  `store.py:181`'s bare `rot_speed = EXCLUDED.rot_speed`,
  `repair_queue.py:136`'s `_HOME_SKILL_SQL`, `launchers.py:961`'s
  `cwd=Path(artifact_path)`, `battery-info.sh:38-44`'s two content scenarios
  (read before that battery was deleted in `08e164188`),
  `test_home_estate_audit.py:400`'s `== 4`. The ONE deferral carries its
  unverifiable-at-Plan flag with the probe that resolves it (§4 last paragraph,
  T12 step 1). No LOCKED external limit is restated without a source.
- [x] CROSS-REFS: PASS — after the final numbering, every internal pointer was
  grepped and checked: §1–§8 all exist as headings; §C3/§C5/§C8/§C9/§C15 all
  exist in §3; T1–T20 all exist as task headings; the only `§18` in the document
  is `database.md §18` (an external rule, correct). The first draft's "§3
  External-API ledger" was a stale pointer from the skill's own numbering and now
  reads §4.
- [x] RED-FIXTURES: PASS — every claimed red was RUN against live code this
  session, not assumed: T1 `SELECT count(*) FROM information_schema.columns …
  parent_id` → **0**; T2 `ArtifactSeed(parent_path=…)` → **TypeError: unexpected
  keyword argument**; T3 `enumerate_estate` yields **0** skill-subtree `.md`
  seeds (149 total today); T5 `_project_skill_category("writing-python")` →
  **`utility`**; T6 `is_home_skill("skill", ".claude/skills/writing-python")` →
  **False** (so the row is not queued today); T10 `store.py:181` overwrites
  `rot_speed` unconditionally; T15 the current regex on `[x](part.md#gone)` →
  **`[]`** (anchored links are invisible to it); A6's hook emitted **20,241**
  bytes per prompt — the measurement that ended it (`08e164188`). Exempt as trivially red: T12/T16/T18 (new module →
  ImportError). Explicitly NOT claimed red and marked as controls, with an
  inverted run required in the commit body: T7, T14, T5's live drift-lock, T3's
  prod-exclusion test.
- [x] PATH-PIN: PASS — every cited path was opened or listed this session.
  Created-by-task paths are marked "(new)": `009_artifact_parts.sql` (T1),
  `tooling/skills/**` (T11–T13), `tooling/selfheal/migrate_passports.py` +
  `tests/tooling/selfheal/test_migrate_passports.py` (T18),
  `tests/tooling/skills/**` (T11–T12). The four bank SOURCES are pinned to their
  live locations (three under `~/.claude/skills/*-workspace/`, one under
  `others/dry-skill-workspace/`).
- [x] BLAST-GREP: PASS — no DI container is touched (this phase has none), so
  the container clause is N/A; the rest was enumerated. Symbols and their sites:
  `enumerate_estate` (2 prod, 8 test), `ArtifactSeed` (9 prod, 46 test),
  `upsert_artifact` (5 prod, 46 test), `sweep_vanished` (2, 9),
  `fetch_home_skill_repairs` (6, 6), `build_passport_audit_launch` (3, 5),
  `_project_skill_category` (2), `is_home_skill` (2 prod, 2 test). (a) Hardcoded
  counts this change invalidates: `test_seed_estate.py::
  test_seed_estate_idempotent_and_seeds_doors`'s `first == second == 12` and
  `live == 12` (T3 step 4), `test_enumerates_all_groups`' exact seed set (T3),
  `test_limits.py`'s `home_skill_repairs_per_run == 4` and
  `test_home_estate_audit.py:400`'s `== 4` (T9). **The selfheal migration count
  IS pinned** — `grep -rn "applied ==" tests/tooling/selfheal/` returned one hit,
  `test_migrate.py:30` against `_MIGRATION_FILES = 8` (:23), read by two tests;
  T1 step 4 bumps it to 9. (The bot's own `test_migrate_fresh_db.py` counts
  `db/migrations/`, a different namespace this phase never touches.) That miss
  is exactly what this gate exists for: the first draft asserted "not pinned
  anywhere" and the grep contradicted it. (b) No cross-namespace FK —
  `parent_id` references `artifacts` in the same schema. (c) No ban-list or
  scope-tuple is extended. (d) Shrink-only ratchets: the phase adds NO `# noqa`
  (the LINT-FORECAST below shows every grown function stays far under its cap)
  and no `container.get(`. (e) Boundary guards for the touched packages:
  `tests/tooling/selfheal/test_model_sql_sync.py` (no enum changes — checked),
  `tests/tooling/selfheal/engine/test_repair_queue.py::
  test_is_home_skill_totality` (the predicate keeps its remaining callers — T6
  removes only the checker's use), `tests/tooling/selfheal/test_estate_sweep.py`
  (nine sweep assertions — T4 extends, never rewrites), and
  `tests/test_rule_guards_drift.py::test_tests_dir_mypy_errors_do_not_grow`
  (ceiling 24 — T20 re-checks it).
- [x] REUSE-CATALOG: PASS — §1's catalog line records the `dry` zone-scope
  carve-out invoked by name, the probe's OWN output (`families in your area: 0`)
  rather than an opinion, the symbol-shard grep and its zero hits, the nearest
  components with why neither is reusable (`libs.flows.topic_turns` — a runtime
  turn conductor, no storage or lifecycle overlap; `libs.llm.mcp.registry` — a
  runtime tool registry, different readers), and the ten pieces of existing
  machinery this phase EXTENDS instead of rewriting.
- [x] LINT-FORECAST: PASS — numbers, measured with
  `ruff check --select PLR0915,PLR0912 --config 'lint.pylint.max-statements=1'`
  (caps: 50 statements, 12 branches, 8 args):
  `run_checker` 28 stmts / 7 branches → post-T6 **≤29 / 7** (the inline
  condition becomes the module-level `wants_passport_audit`, so branches do not
  grow); `enumerate_estate` 17 / 8 → post-T3 **19 / 8** (the two part loops live
  inside `_part_seeds`, not here); `sweep_vanished` 16 / 5 → post-T4 **17 / 5**;
  `upsert_artifact` 2 → **2** (one more argument, not a statement);
  `build_passport_audit_launch` 3 stmts / 5 params → post-T8 **5 / 6**;
  `fetch_home_skill_repairs` 2 → **3**; `_repo_seed` 6 params → post-T5 **7**;
  `scan_artifact` 15 / 6 → unchanged (T7 adds only a test). Nothing approaches a
  cap, so no extraction task is needed and no suppression is planned. Every code
  block handed to Execute — production and test alike — carries typed
  signatures. Line width: `awk 'length > 88'` over the whole document returns 22
  lines, none of them Python — 19 markdown table rows (§1's measurements, §4's
  ledger), the JSON `comment` string in `retired.json` (JSON, which ruff never
  reads), one backticked example row shape in T11's prose, and one long
  `--artifact <path>` inside T20's shell command. **Every PYTHON line inside a
  fence is ≤88** (the two that were not — T18's `migrate_passports(` call and
  its `fetchval` string — were rewrapped during this gate).

