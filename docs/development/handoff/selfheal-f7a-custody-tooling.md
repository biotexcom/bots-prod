# Hand-off — selfheal-f7a — custody tooling

**Backlog row:** `docs/development/backlog.md` → section «selfheal (autonomous
self-repair machine…)» → "selfheal-f7a — custody tooling".
**Design:** `docs/development/plans/2026-08-18-selfheal-f7a-custody-tooling-design.md`
(READ FIRST — the full spec; §A7 grill + §A8 self-review are part of it).
**Plan:** `docs/development/plans/2026-08-18-selfheal-f7a-custody-tooling-plan.md`
(READ IN FULL — twenty tasks; §1 carries the measured baseline, §3 the fifteen
resolved ambiguities, §8 the gate).

## Checklist
- [x] Design · commit `e7f0a2fbf` (doc authored/settled earlier same day:
  `053b44a36` second edition after three reviews, `b39a46c18` pair self-review)
- [x] Plan · commit `e0aa5ce6d`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Phase 1 of 2 of the skills restructure: build the CUSTODY TOOLING before any skill
content moves (f7b). Code only, no skill content edits. Deliverables = design's
Definition of done 1–7: repo knowledge skills join the passport/TTL audit regime;
every part file registered with `parent_id` + its own clock; the trigger probe bank
harvested (FOUR banks, 80 questions) with a runner and a per-model baseline; three
guards (size repo-wide, links-with-anchors, description-union); command rows can
carry `verified_at`/`rot_speed` (the CHECK is f10's, not ours); A6 settled; the
passport migration script exists, mapping-as-input, tested against a registry copy.

## LOCKED decisions
Design-stage (unchanged):
- Two phases: f7a code / f7b content; f7b starts only after f7a — design header.
- NOT machine-executed; the machine inherits the MAINTENANCE — design header.
- Audit selection by truth, not address: `kind='skill' AND category='knowledge'`
  replaces `is_home_skill(...)` in the passport-queue branch (A1.1). Verified safe
  on live data — the 24 home knowledge rows already carry `category='knowledge'`
  (grill A7.4; re-measured at Plan, `psql -d selfheal` group-by in plan §1).
- Audit cap 4 → 8 per run — owner's number 2026-08-18; f7b re-counts the
  still-volatile parts and re-tunes to an eight-week full round.
- Command freshness splits: the RECORD here, the CHECK in `selfheal-f10` — owner
  2026-08-18 (A5).
- The old-row → part mapping is f7b-time INPUT DATA; f7a tests the migration script
  with a synthetic mapping only (A1.4, grill A7.2).
- Part precedence: the part row wins; the head row covers only `SKILL.md` (A3.2).
- "Cascade on delete" = `invalid_at` propagation in the retire/sweep path, never an
  `ON DELETE CASCADE` FK (A3.2, grill A7.3).
- Clockless parts ride the EXISTING mechanism — `rot_speed=NULL` → `_ttl_days` None
  (`tooling/selfheal/checker.py:157-163`, re-read at Plan); registration merely
  allows NULL per part (A3.4, grill A7.5).

Plan-stage (new — the design left each of these open; full reasoning in plan §3):
- **C3, the phase's load-bearing new rule:** a row with NO clock is off the
  freshness regime — no TTL finding (already true) AND no passport-audit row (T6
  adds the second half). It is what makes parts inert until f7b clocks them, what
  keeps a command's passport unchecked until f10, and what stops 139 fresh part
  rows from flooding the audit queue.
- **C1/C2:** repo skills default to `category='knowledge'` with `rot_speed=slow`;
  `_UTILITY_REPO_SKILLS = {webapp-audit, webapp-lint, webapp-test}` keeps today's
  three doing-tools where they are. Measured: the flip moves ZERO live rows.
- **C4:** a part is `kind='skill'` with `parent_id IS NOT NULL` — no new `kind`.
- **C7:** repo knowledge PASSPORT rows ride the AUDIT lane (one extra disjunct in
  `_HOME_SKILL_SQL`); their CONTENT fixes stay in the git lane. No new works leg.
- **C8:** BUILD the trigger runner, do not bend `skill-creator`'s `run_eval.py`.
- **C9:** the runner measures inside a throwaway project that symlinks only
  `.claude/skills` — no CLAUDE.md, no hooks, no commands.
- **C15:** prod skills (`ai/surfaces/qa-assistant/**`, 33 heads, `door_brain`
  CLOSED) get NO part rows; they have 0 part files today anyway.

Owner's words in chat, 2026-08-18 (all three settled AFTER the plan was
committed — none of them is a pending question any more):
- `skill-eval.sh` removed ENTIRELY, `settings.json` edit included — «удаляй
  полностью сам я разрешаю». Landed in `08e164188`. A one-time authorisation for
  that one change; `settings.json` stays his button.
- `home_skill_budget_usd` stays **$8** — «оставь как есть 8 долларов сейчас».
  The money is the real ceiling now, not the count of 8.
- The parallel repair-queue question (rows 1002/1200/1202) — «забудь об этом».
  Dropped; never re-raise it.

## SCOPE of next step
Execute stage: work the plan's twenty tasks in graph order, one commit each,
TDD throughout. The zone is `tooling/selfheal/**` (checker · seed_estate · store ·
engine/{repair_queue,launchers,limits} · a new `migrate_passports.py` · migration
`009_artifact_parts.sql`), a NEW `tooling/skills/trigger_bank/**` tree,
`tests/tooling/{selfheal,skills}/**` and `tests/test_skill_size_drift.py`. No hook
and no `settings.json` work remains — A6's hook half already shipped (below).
Two tasks carry a live action rather than only code: T13 spends real model calls
(the baseline) and T18 rehearses against a copy of the live registry.

## READ-FIRST
1. The PLAN in full — it is the executable document; the design is its source.
2. The design doc IN FULL (§A7/§A8 carry what was verified vs deferred).
3. `tooling/selfheal/checker.py` (`run_checker`'s passport branch, `_ttl_days`,
   `scan_artifact`) + `tooling/selfheal/seed_estate.py` (`_project_skill_category`,
   `enumerate_estate`, `sweep_vanished`) — the code T3/T5/T6 rewrite.
4. `tooling/selfheal/engine/{repair_queue.py,home_estate.py,launchers.py}` — the
   lane split, the audit branch, the launch builder T8 touches.
5. Sibling design `2026-08-18-selfheal-f7b-skills-move-design.md` §4/§5 — what f7a
   must NOT do and what it must leave ready.
6. `docs/system/tooling/selfheal.md` — the shipped-state spec; T19 syncs it, and its
   «home lane» section states a rule T8 falsifies.

## GOTCHAS
- **Re-derive every count before you task against it.** The design's "191 part
  files" is 139 once `*-workspace` files (which belong to no `SKILL.md`) are
  excluded; the Plan session found it by running the walk, not by re-reading. The
  same habit applies to anything numeric below.
- **The selfheal migration number is a CHECK, not a number:**
  `ls tooling/selfheal/db/migrations/` at Execute time. As of the Plan commit the
  next free one is 009 — and `tests/tooling/selfheal/test_migrate.py:23`'s
  `_MIGRATION_FILES` must be bumped in the SAME task or two tests go red.
- **The four `trigger-eval.json` banks live in deletion-candidate space** (three in
  home `*-workspace` dirs slated by D11, one in gitignored
  `others/dry-skill-workspace/`). T11 harvests them FIRST; 80 written questions die
  otherwise. Verify they are still there before starting:
  `find ~/.claude /root/clinic-bot/others -name trigger-eval.json`.
- **`tooling/selfheal/**` is EXCLUDED from the artifact registry** (the machine
  never repairs its own engine) — but this is CYCLE work, which the breaker does
  not gate (`selfheal.md` §Circuit breaker SCOPE); ship through the normal contract.
- **A6's hook half is ALREADY DONE — do not redo it.** The owner ordered
  `skill-eval.sh` removed outright during the Plan session (it printed 20,241
  characters of skill catalogue into every prompt, duplicating what the harness
  hands over natively) and authorised the `settings.json` edit himself. Commit
  `08e164188`: registration, script, `battery-info.sh`, its manifest row and the
  spec's battery row all gone; `battery-c.sh` scenario 13f repointed at
  `battery-gates.sh`; `.claude/approved-config.sha256` re-stamped (31 files,
  `sha256sum -c` clean); `battery-c: ALL PASS`; `uv run pytest tests/` → 9979
  passed, 7 skipped, 1 xfailed. Journaled as repair 1210. **T17 now covers only
  the `disable-model-invocation` docstring**, and it opens with the one-command
  check that the removal really landed. `settings.json` stays the owner's button —
  that single edit was his call, not a precedent.
- **Two of the three guards have no live data** (zero anchored `.md#` links, zero
  retired skill names exist today), so each MUST ship a red-fixture positive
  control or it goes vacuously green forever.
- **The T12 runner's one unverified fact** is the `Skill` tool-call input key. The
  Plan's live probe caught `Bash`/`Read` calls, not a `Skill` call — T12 step 1 is a
  five-minute probe that prints the real block before the parser is written.
- **T13 spends real model calls** (80 questions × 3 models) on the shared Max 20x
  rate limit. Off-hours, `--workers 4`, append-only JSONL so a stall resumes.
- **T9's side effect is SETTLED — do not re-raise it.** The cap rises to 8 while
  `home_skill_budget_usd` stays **$8**: owner 2026-08-18, «оставь как есть 8
  долларов сейчас». Expect on a Saturday: at ~$1.5 per audit about five run and
  the rest are counted `skipped` with `home_lane_budget_stop`. That is the
  intended shape now, not a defect to report.
- **Open repair rows** (re-read them, do not trust this line:
  `psql -d selfheal -c "SELECT id, status, repair_class FROM repairs WHERE status
  IN ('open','waiting','shadowing')"`). At Plan time: 1002, 1200, 1202 open; 457,
  776, 999, 1000, 1001 shadowing. **1202** (`skill_content_stale` on
  `/root/.claude/skills/postgres-patterns`) is the live row T18's script re-points.
- The artifacts table already has every column the phase needs EXCEPT `parent_id`
  (`verified_at`, `verified_version`, `rot_speed`, `rot_ttl_days`, `owner_pinned`,
  `invalid_at`, `has_probe_bank` all present — re-read from `001_init.sql` at Plan).
- **DB tests need the test-PG container.** `docker compose -f
  deployment/dev/compose.test.yaml up -d` once, or every selfheal DB test SKIPS and
  a green run means nothing.

## NOT DONE / residual (mandatory)
- No code, no tests, no migration written — Plan produces the plan only.
- The `Skill` tool-call input key is NOT verified (see GOTCHAS) — flagged in the
  plan §4 as the phase's single unverifiable-at-Plan fact with its probe step.
- The per-model baseline (A2.5) NOT run — it is T13, Execute work.
- `artifacts.has_probe_bank` still has no writer even though four banks land in the
  repo at T11 — deliberately out of scope, journaled at T20.
- The owner has NOT re-read the post-grill design edits (`e7f0a2fbf`) or this plan;
  his veto channel is post-hoc per the door contract.
- Selfheal observations journaled this session: **2** — repair 1210
  (`owner-correction`: the `skill-eval.sh` removal and everything it took with
  it) and repair 1211 (`rule-gap`: `settings.json` is called CLOSED FOREVER but
  nothing binds the WRITE — the watchman detects and names drift at
  settings-reload time and the same session can re-stamp it away, so the door's
  real property is visibility, not prevention). The two findings with no landed
  change yet (the design's 191-vs-139 count, `has_probe_bank`'s missing writer)
  are still T20's at Execute.

## Self-review (mandatory)
- **Scope moved mid-stage, and the plan had to follow it.** A6's hook half was a
  planned Execute task until the owner said "delete it entirely" in chat; it
  shipped in `08e164188` and T17, §C10, §1's battery row, the coverage map and
  four self-verify lines were all re-pointed in the same sitting. Lesson worth
  keeping: when a finding gets an owner decision DURING a stage, the artifacts of
  that stage are edited immediately — a plan that still schedules finished work
  is how an executor redoes it.
- **MISS caught in-stage:** the self-verify gate found `test_migrate.py`'s
  `_MIGRATION_FILES = 8` only because BLAST-GREP was RUN rather than reasoned
  about — the first draft asserted "the migration count is not pinned anywhere".
  Habit for Execute: run the grep, then write the sentence.
- **MISS caught in-stage (2):** the first draft said `_part_seeds` is called from
  "both skill loops" — there are THREE (repo, home, prod). Reading a function
  against ITSELF, not only against the design, is what surfaced it.
- **TWICE:** the reuse-catalog step was started as a full 15-shard read before the
  `dry` skill's own zone-scope carve-out turned out to cover exactly this case
  (`tooling/`-only zone + a zero-hit probe). Reading the skill's §4 first would have
  saved the detour — worth ~35k tokens next time.
- **SIMPLER:** three separate design asks (clockless parts, command records, no
  audit stampede) collapsed into ONE rule (§C3). Looking for the shared root before
  writing three mechanisms is the reusable move.
- **TIME leak:** the first live `claude -p` probe was piped through `head -c`, so
  its output was truncated and the run had to be repeated to capture the stream —
  redirect to a file first, inspect second.

## NEXT
Execute — invoke `dev-execute` → work the plan's T1…T20 in graph order, one commit
per task (fresh `/clear`'d session; session model per `.claude/rules/agent-models.md`
= Opus 5 + xhigh).

## OUT of scope
- ANY skill content move, split, rename or pointer conversion — f7b's.
- Authoring the four group `SKILL.md` index files — f7b's.
- The COMMAND freshness CHECK (a probe per command) — `selfheal-f10`'s.
- Deleting the `*-workspace` dirs or the broken `supabase-postgres-best-practices`
  symlink — f7b B6's; f7a only COPIES their banks out.
- `.claude/settings.json` — owner's button, forever.
- `~/.claude` estate content beyond READING the probe banks and the skills the
  baseline measures.
