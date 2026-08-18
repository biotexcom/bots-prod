# Hand-off — selfheal-f7a — custody tooling

**Backlog row:** `docs/development/backlog.md` → section «selfheal (autonomous
self-repair machine…)» → "selfheal-f7a — custody tooling".
**Design:** `docs/development/plans/2026-08-18-selfheal-f7a-custody-tooling-design.md`
(READ FIRST — the full spec; §A7 grill + §A8 self-review are part of it).
**Plan:** `docs/development/plans/2026-08-18-selfheal-f7a-custody-tooling-plan.md`
(READ IN FULL — twenty tasks; §1 the measured baseline, §3 the fifteen resolved
ambiguities, §8 the gate. T9 step 3 carries an AMENDED-at-Execute note.)
**Ledger:** `docs/development/ledger.md` — the Execute step ledger.

## Checklist
- [x] Design · commit `e7f0a2fbf` (doc authored/settled earlier same day:
  `053b44a36` second edition after three reviews, `b39a46c18` pair self-review)
- [x] Plan · commit `e0aa5ce6d`
- [x] Execute · commit `c2de69208` (T20 close; 26 commits from `876952b52`)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Phase 1 of 2 of the skills restructure: the CUSTODY TOOLING, built before any
skill content moves (f7b). Code only, no skill content edits. Shipped: repo
knowledge skills join the passport/TTL regime; every part file is registered
with `parent_id` and its own clock; the trigger probe bank is harvested (four
banks, 80 questions) with a runner and a per-model baseline; three guards;
command rows can carry `verified_at`/`rot_speed`; A6 settled; the passport
migration script exists and was rehearsed against a copy of the live registry.

## LOCKED decisions
Design-stage (unchanged, all shipped):
- Two phases: f7a code / f7b content; f7b starts only after f7a.
- NOT machine-executed; the machine inherits the MAINTENANCE.
- Audit selection by truth, not address (A1.1) — shipped as
  `checker.py::wants_passport_audit`.
- Audit cap 4 → 8 — owner's number 2026-08-18. Shipped.
- Command freshness splits: the RECORD here, the CHECK in `selfheal-f10` (A5).
- The old-row → part mapping is f7b-time INPUT DATA (A1.4, grill A7.2).
- Part precedence: the part row wins; the head covers only `SKILL.md` (A3.2) —
  pinned by `test_checker.py::test_a_head_scans_only_its_own_skill_md`.
- "Cascade on delete" = `invalid_at` propagation in the sweep path, never an
  `ON DELETE CASCADE` FK (A3.2, grill A7.3). Shipped in `sweep_vanished`.
- Clockless parts ride the EXISTING mechanism (`rot_speed=NULL` ⇒ `_ttl_days`
  None) (A3.4, grill A7.5).

Plan-stage (all shipped):
- **C3, the phase's load-bearing rule:** a row with NO clock is off the
  freshness regime — no TTL finding AND no passport-audit row.
- **C1/C2:** repo skills default to `category='knowledge'` with
  `rot_speed=slow`; `_UTILITY_REPO_SKILLS = {webapp-audit, webapp-lint,
  webapp-test}`. Measured: the flip moves ZERO live rows.
- **C4:** a part is `kind='skill'` with `parent_id IS NOT NULL` — no new `kind`.
- **C7:** repo knowledge PASSPORT rows ride the AUDIT lane; CONTENT fixes stay
  in the git lane. No new works leg.
- **C8:** BUILD the trigger runner (done), do not bend `run_eval.py`.
- **C9:** the runner measures inside a throwaway project symlinking only
  `.claude/skills`.
- **C15:** prod skills get NO part rows (`door_brain` CLOSED).

Execute-stage (NEW — decided here, each with its evidence):
- **A part INHERITS its head's category** (`seed_estate.py::_part_seeds`). The
  plan left it unspecified. Required, not cosmetic: `wants_passport_audit`
  needs `category='knowledge'`, so a category-less part could never be audited
  even after f7b clocked it — the per-part clock would be unreachable
  machinery. Pinned in `test_parts_are_registered_under_their_head`.
- **`rot_speed` gets the same COALESCE the passport pair has** (`store.py`).
  RED was `assert None == 'slow'`: the weekly refresh cleared a stamped
  command's clock, and would have cleared f7b's per-part clocks too.
- **The cap test derives its row count from the cap**
  (`test_home_estate_audit.py`) — the plan's literal instruction would have
  left a test that proves nothing. Plan amended in `1a955b5bc`.
- **The trigger harness lives in the system temp dir**, not beside its output
  (`451ad267e`) — the old default committed a machine-specific symlink.
- **An errored bank row is NOT "asked"** (`f0a862a28`), so re-running fills
  holes instead of freezing transient failures into the baseline.

Owner's words in chat, 2026-08-18 (settled — none is a pending question):
- `skill-eval.sh` removed ENTIRELY, `settings.json` edit included — «удаляй
  полностью сам я разрешаю». Landed in `08e164188`. A one-time authorisation;
  `settings.json` stays his button and NO task in this phase opened it.
- `home_skill_budget_usd` stays **$8** — «оставь как есть 8 долларов сейчас».
- The parallel repair-queue question (rows 1002/1200/1202) — «забудь об этом».
  Dropped; never re-raise it.
- **The trigger baseline is POST-WORK's to finish, not f7b's, and it is not to
  be rationed** — «пусть это сделает пост ворк я сейчас запущу и не боится за
  токены» (2026-08-18). This SUPERSEDES the Execute-stage line that assigned
  the top-up to f7b; see NOT DONE for the command and the 162 missing rows.

## SCOPE of next step
Post-work stage: the strict sequential quality gate over this phase's 26
commits (`876952b52..c2de69208`), PLUS one piece of real work the owner
assigned to this stage on 2026-08-18 — finishing the trigger baseline (162
missing questions; see NOT DONE for the command, the per-model counts and the
owner's own words). The diff is `tooling/selfheal/**`,
`tooling/skills/**` (new tree), `tests/tooling/**`,
`tests/test_skill_size_drift.py`, `tests/test_skill_descriptions.py` (new),
`docs/system/tooling/selfheal.md`, plus one plan amendment. No `apps/`, no
`libs/`, no `ai/`, no hook, no `settings.json`.

## READ-FIRST
1. `docs/development/ledger.md` — the Execute step ledger: what each step
   verified, the radar result, the twin-check verdict, the retired-behaviour
   sweep and the ONE plan amendment.
2. The plan §7 spec-coverage map — every design requirement → its task, so a
   reviewer can check coverage without re-deriving it.
3. `tooling/skills/trigger_bank/baseline/README.md` — READ THIS BEFORE
   trusting any baseline number. It is PARTIAL and says so (see NOT DONE).
4. `docs/system/tooling/selfheal.md` — synced at T19; its «home lane» section
   is the part most changed by this phase.
5. `tooling/selfheal/migrate_passports.py` — the phase's highest-blast tool.
   Its rehearsal evidence is in commit `b98922f80`'s body.

## GOTCHAS
- **DB tests need the test-PG container** — `docker compose -f
  deployment/dev/compose.test.yaml up -d` once, or every selfheal DB test
  SKIPS and a green run means nothing. (It was up for this whole stage.)
- **Run the FULL suite, not a subset.** `tests/test_tree_walk_helper_drift.py`
  caught a raw `rglob` I had added to `test_skill_size_drift.py`, and it went
  red ONLY in `uv run pytest tests/` — every per-file run was green. That guard
  exists because a raw walk scans a leftover worktree checkout and phantom-REDs.
- **Three of the plan's own test sketches were vacuous or wrong** and were
  rewritten before commit (journalled, repair 1215): T4's cascade test passed
  against the unfixed code with `present=set()`; T14's "reaches nested parts"
  counted paths containing a slash, which is 37/37 including heads; T7's
  fixture cited a file absent from `tmp_path`, so the head reported its own
  drift. Treat a supplied assertion as unproven until you have seen it fail.
- **The live `selfheal` DB was never written to.** T18's rehearsal ran on a
  `pg_dump` copy (`selfheal_rehearsal`, dropped afterwards); the live registry
  is byte-unchanged — retired-row count 5 before and after, repair 1202 still
  `open` on `/root/.claude/skills/postgres-patterns`.
- **The migration number is a CHECK, not a number:** `ls
  tooling/selfheal/db/migrations/`. 009 was free and is now taken;
  `tests/tooling/selfheal/test_migrate.py`'s `_MIGRATION_FILES` must be bumped
  in the SAME task as any new file, or two tests go red.
- **`tests/` mypy is AT its ceiling**, not under it: `mypy tests/` → exactly
  24, and `_TESTS_MYPY_CEILING` is 24 (24 passes, 25 fails). All 24 sit in
  files this phase never touched. Any new `tests/` error in Post-work must be
  fixed, not absorbed.
- **`has_probe_bank` still has no writer** even though four banks now live in
  the repo (journalled, repair 1213) — deliberately out of scope.
- **The four bank SOURCES still exist** under `~/.claude/skills/*-workspace/`
  and `others/dry-skill-workspace/`, so the harvest stays verifiable against
  them until f7b B6 deletes them.
- Re-read the open repair rows rather than trusting this line:
  `psql -d selfheal -c "SELECT id, status, repair_class FROM repairs WHERE
  status IN ('open','waiting','shadowing')"`.

## NOT DONE / residual (mandatory)
- **DoD 3 is PARTIALLY met — the per-model baseline is INCOMPLETE.** haiku: 80
  asked, 64 scored, 16 errored, 38 correct (59.4 %). sonnet: 41 asked, only 14
  scored — a selection-biased fragment, NOT a baseline. `claude-opus-5`: NEVER
  RUN. The run was stopped deliberately part-way: the CLI returned
  `error_during_execution` at a rate growing with the tier (haiku 20 %, sonnet
  66 %) while a standalone retry of a failed question succeeds, so it is
  transient load on the SHARED Max 20x allowance that the bot's PRODUCTION
  Claude surfaces draw on (`claude-budget.md`). That is the plan's own
  prescribed response, not an improvisation (T13 risk line: "a partial
  baseline that says so is worth more than a complete one nobody can trust").
  **POST-WORK COMPLETES IT — owner's decision, 2026-08-18, in chat:** «пусть
  это сделает пост ворк я сейчас запущу и не боится за токены». So this is
  YOUR task, Post-work session, not f7b's — and you are explicitly told NOT to
  hold back on the spend. Run all three models to a full 80.
  - The command is in `tooling/skills/trigger_bank/baseline/README.md`.
  - **162 questions are missing**, not 240: haiku 16, sonnet 66, opus 80. The
    runner is append-only and an errored row no longer counts as asked
    (`f0a862a28`), so re-running the SAME command per model fills only the
    holes and never re-asks the 78 already answered.
  - Run one model at a time. `--workers 2` rather than 4: at 4 the CLI failed
    20 % of haiku and 66 % of sonnet sessions. This is throughput advice, not
    thrift — the failures WASTE the allowance, so a slower run finishes with
    fewer sessions spent, which is exactly what the owner's instruction wants.
  - The real constraint was never a token bill (there is none — it is a
    subscription): it is the SHARED allowance the bot's production surfaces
    draw on. Deep night makes that risk negligible, which is why the owner's
    "don't be timid" is sound. If it is ever run inside working hours,
    managers can hit «Лимит запросов».
  - When the three files reach 80 lines each, REWRITE
    `baseline/README.md` — it currently documents the partial state and would
    otherwise become a lie about complete data.
- The owner has NOT re-read the design edits, the plan, or this stage's diff;
  his veto channel is post-hoc per the door contract.
- `artifacts.has_probe_bank` has no writer (repair 1213).
- The design doc still says "191 part files"; the measured number is 139
  (repair 1212). The PLAN states 139; the design was not edited — a Design-doc
  edit is not this stage's to make.
- Selfheal observations journaled this session: **4** — repairs 1212
  (`doc_drift`, the 191-vs-139 count), 1213 (`rule_gap`, `has_probe_bank` has
  no writer), 1214 (`rule_gap`, C3's command claim holds only while no command
  has a clock — `scan_artifact` never looks at `kind`), 1215 (`rule_gap`, the
  three vacuous plan-supplied test sketches, with a concrete suggestion for
  `dev-plan`'s RED-FIXTURES gate).

## Self-review (mandatory)
- **MISSED, then caught by a gate rather than by me:** I added a raw
  `rglob` fallback to `_broken_links` (T15) even after noting in my own head
  that this module's contract is git's file list. `test_tree_walk_helper_drift`
  caught it in the full-suite run. The habit worth keeping: when a helper's
  own module docstring states an enumeration contract, the new helper obeys it
  from the first draft instead of "defaulting for convenience".
- **MISSED, caught by `git show --stat`:** the T13 commit carried a
  machine-specific absolute symlink into git because the runner defaulted its
  scratch harness to `out.parent/.harness`. Fixed at the root (temp dir), but
  the lesson is that a tool which WRITES into a committed directory needs its
  scratch path decided when the tool is written, not when it first runs.
- **DID TWICE:** I resolved the same artifact paths twice inside
  `migrate_passports` (once for the stamp targets, once for the owner check)
  in the first draft, and cleaned it up in the REFACTOR phase while green.
  Noticing it during the green step rather than at review is the cheap moment.
- **SIMPLER:** T8's plan risk note asked for a test comparing the two lane SQL
  strings. The behavioural version —
  `test_every_open_row_lands_in_exactly_one_lane` — is both simpler and
  stronger: it asserts the union is every open row and the intersection is
  empty, which is what the invariant actually means, and it survives a
  rewrite of the SQL.
- **TIME leak:** the T13 baseline. I launched all three models sequentially in
  one background script and let it run ~25 minutes before reading the error
  rate. Checking the error rate after the FIRST model (haiku, 20 % failures)
  would have surfaced the rate-limit pressure ~15 minutes earlier and saved
  the sonnet spend that produced unusable data.

## NEXT
Post-work — invoke `dev-post-work` (fresh `/clear`'d session; session model per
`.claude/rules/agent-models.md` = Fable + ultracode, writer ≠ reviewer).

## OUT of scope
- ANY skill content move, split, rename or pointer conversion — f7b's.
- Authoring the four group `SKILL.md` index files — f7b's.
- The COMMAND freshness CHECK (a probe per command) — `selfheal-f10`'s.
- Deleting the `*-workspace` dirs or the broken
  `supabase-postgres-best-practices` symlink — f7b B6's.
- `.claude/settings.json` — owner's button, forever.
- `~/.claude` estate content beyond READING the probe banks and the skills the
  baseline measures.
