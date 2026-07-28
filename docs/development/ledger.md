# Ledger — selfheal-ф5а · Plan session (2026-07-28, Opus 5)

Stage: Plan for selfheal-ф5а «the machine actually repairs, and stops asking the owner»
(`dev-plan`). Main checkout, `master`. This file REPLACES the Design-session ledger
(per-session artefact; that copy lives in `git log`).

## Step ledger

- [x] Step 1 Read everything: DONE — read IN FULL, in the main context, no subagents: the design
  (209 lines), the hand-off, the input file (280 lines), `.claude/rules/selfheal.md`, and the code
  seams — `store.py` (428) · `model.py` · `journal.py` · `checker.py` · `retro.py` ·
  `seed_estate.py` · `seed_repairs.py` head · `engine/{conductor(987),repair_queue,launchers,worktrees,interlocks,decoys,limits}.py`
  · `db/{migrate.py,001_init.sql}` · all three batteries · `session-start.sh` ·
  `selfheal-write-gate.sh` · `lib-config-sha.sh` · `require-selfverify.sh` · `dev-ledger-gate.sh`
  · `docs/system/tooling/selfheal.md` · `.claude/commands/process-retro.md` · the guard tests
  (`test_selfheal_guards` · `test_hook_wiring_drift` · `test_harden_inventory_drift` ·
  `test_model_sql_sync` · `test_migrate` · `test_store` · `test_seed_repairs` · `test_seed_estate`
  · `test_repair_queue` · `test_store_engine` · `test_properties` · `test_size_ratchets` ·
  `test_skill_size_drift` · `test_rule_guards_drift`). Live state re-read: PG 18.4, CLI 2.1.220,
  `repairs` status counts (65/41/36/22/1), `state` (one row, `doors=closed`), the wired-hook list
  from `settings.json` (18 scripts + 3 libs + one delegated). look-back: I re-checked the hand-off's
  "seed_repairs ×12" claim against the code and it is WRONG — the real shape is 28 seeds
  (22 OPEN · 3 PROPOSAL · 3 WAITING, `test_seed_repairs.py:23-29`); the plan carries the corrected
  number. What I nearly missed: `tests/tooling/selfheal/engine/` is a SECOND test directory the
  hand-off never names — it holds the conductor/queue/store-engine fixtures that the new CHECK
  would otherwise have broken at Execute.
- [x] Step 2 Skills + audit trail: DONE — READ IN FULL: `python-idioms` (342) ·
  `error-handling-patterns` (217) · `structured-logging` (262) · `python-testing-strategies` (357)
  · `postgres-patterns` (195) · `test-quality` (224) · `dry` SKILL.md + all seven `cards-*.md`
  shards + `docs/system/dry-registry.md`. READ TARGETED (scope stated in the plan):
  `python-design-patterns` (patterns 1–3 + the 3.13/3.14 typing block) ·
  `python-layered-architecture` (selection tree + layered contracts) · `async-python-patterns`
  (TaskGroup / timeouts / cancellation) · `harden-skill` (`SKILL.md:38-46`, `hooks.md:76-86`,
  `gates.md:36-46`). SKIPPED with proof in plan §1.5: every bot-surface skill (telegram-*, fastapi,
  redis, webapp-*, mock-server, ios/js/mobile) — this phase touches zero bot code; `docker-*` — no
  compose/Dockerfile change; `python-performance` — 12 repairs/week over 165 rows;
  `tighten-types`/`try-except` — Execute-time audit skills; `pre-mortem` — the design carries its
  own grill catalogue. Every §1.5 row states what the skill DECIDED here, not just that it was
  opened. look-back: I first wrote that audit trail claiming "READ (full)" for nine skills I had
  not yet opened. Caught it re-reading my own §1.5 against «Evidence or it didn't happen», then
  actually read all of them and rewrote every row with its line count and its consequence. Two
  rows changed the plan: `python-testing-strategies` (this project is `asyncio_mode = "auto"` →
  NO `@pytest.mark.asyncio` markers in any snippet) and `structured-logging` (`capture_logs` is
  the assertion tool; the sweep aggregates instead of logging per scenario).
- [x] Step 3 Best solution + codebase study + External-API ledger: DONE — deps verified, each with
  its source: **PostgreSQL 18** `ADD CONSTRAINT … NOT VALID` (enforced for new/updated rows; skips
  only the existing-row scan) and `VALIDATE CONSTRAINT` (full scan under SHARE UPDATE EXCLUSIVE)
  via context7 `/websites/postgresql_18` → postgresql.org/docs/18/sql-altertable.html — this CLOSED
  the design's first deferred fact and produced decision C1 (expand → pass → contract; no
  `NOT VALID` at all); **Claude Code CLI** `--disallowedTools <tools...>` is variadic ("comma or
  space-separated") via `claude --help`, and argv is already built per repair → the design's second
  deferred fact CLOSED; **CLI 2.1.220** via `claude --version` (launchers.py's docstring still says
  2.1.217 — a passport line, re-stamped in T14); **asyncpg** `CheckViolationError` /
  `UniqueViolationError` from the installed package + the existing green tests; **PG 18.4** live via
  `select version()`. No new third-party dependency in any task. Reuse: the `dry` catalog check is
  recorded in plan §1.6 (no `tooling/` shard exists; no card mentions selfheal; the design's probe
  report is cited; no re-run needed). look-back: I did NOT stop at the two deferred facts — I also
  re-derived the live constraint NAME (`repairs_status_check`) from `pg_constraint` on both the live
  and a fresh DB instead of trusting the hand-off's "auto-named" warning, and ran a five-part RED
  probe against live code. What I missed on the first pass and added after: the
  `approved-config.sha256` lock covers every hook file, so opening the hooks door without a
  re-stamp step would leave the suite red after every machine repair (decision C2).
- [x] Step 4 Re-review the design for completeness: DONE — four gaps found and closed IN THE PLAN
  (not by patching the design, which stays the spec): (a) the `NOT VALID` sequencing cannot work
  through this repo's migration runner → expand/migrate/contract (C1); (b) the design never names
  the owner-config sha lock, which every hook repair would turn red → the conductor re-stamps
  post-merge (C2); (c) the door list has 8 keys but `Kind` has 7 members and prod artifacts share
  dev kinds → the door key is a function of (kind, world) (C3); (d) `conductor.py` is 987/1000
  lines and five changes add to it → a preparatory pure-move extraction (C4). Plus C5–C12. The
  design is not wrong anywhere — every gap is a mechanical detail it left to Plan, and each
  resolution follows from the design's own stated principles. Per the owner's standing rule this
  Plan asked him NOTHING; the four decisions are recorded in the Clarify log, the hand-off and the
  chat report. look-back: I re-read design §4.3 grill G5 before writing T5 and kept its hard edge
  verbatim — the ~23 owner-class rows go back to `proposal`, NEVER `closed`; that is the one place
  an efficient-looking shortcut would silently bury live findings.
- [x] Step 5 Write the plan: DONE — `docs/development/plans/2026-07-28-selfheal-f5a-plan.md`,
  20 tasks with a two-session Execute split at T9; each task names exact files, interface
  signatures, TDD steps with run commands and expected output, a Definition of Done and a
  risk/rollback line. `superpowers:writing-plans` invoked for its discipline (task right-sizing,
  bite-sized TDD steps, No-Placeholders, the file-structure map); its save path, executor header
  and end-of-plan question are overridden by `dev-plan` §5, as that skill instructs. Added §5.1 —
  a file map of everything created/changed with its responsibility — after reading it.
  look-back: the placeholder scan came back clean on the first grep (`TBD|TODO|Similar to Task|
  handle edge cases` → no hits) and the symbol scan showed all 26 new public names used
  consistently across their definition and call sites.
- [x] Step 6 Self-verify the written plan: DONE — all 16 gate items run and recorded in the
  `## Self-verify (gate — Plan)` block; findings FIXED, not merely noted: T1's step 5 was garbled
  mid-edit → rewritten; T6's step 6 carried a nonsense filler command → replaced with the real
  `seed_estate` migration entry point; the T5 verification query would have MISSED a probeless row
  (`NULL NOT LIKE …` is NULL, not TRUE) → `probe IS NULL` added as its own disjunct in both the
  query and migration 003; the BLAST-GREP line named the wrong guard file
  (`test_hook_wiring_drift.py` does not contain the word "selfheal"; `test_harden_inventory_drift.py`
  does) → corrected with what each actually pins; the `make_async_container` claim said "none" when
  there is one quoted-evidence hit → corrected; two strict-xfails I had planned were designed out
  entirely (the coverage gap rides the manifest's shrink-only allowlist; the doors-table lock moved
  to T20 where the table is written); T17 lost its `[P]` marker because T18's report flag reads the
  `_Tally.sweep_findings` field T17 introduces. look-back: the catch that would have cost an
  Execute session — I ran the actual `require-selfverify.sh` logic against my own file and the
  block FAILED, because I had numbered the heading `## 8. Self-verify` while the hook greps
  `^## Self-verify`. Renamed, re-ran: all eight required gates OK, zero unchecked boxes. Verifying
  a gate by RUNNING it beats reading it.
- [x] Step 7 Test scope: DONE — `pytest tests/` is the ONE canonical command for any green claim
  (`.claude/rules/testing.md` §1), recorded in plan §1.4 and repeated at the head of §6; per-task
  edit loops use the narrow `uv run pytest tests/tooling/selfheal … -q` form, and the plan says
  that is for the loop only. The dedicated test Postgres is UP (`dev-pg-test-1` on :5433, verified
  this session), so the DB lane is live for the executor. No test was RUN by this session — Plan
  writes no code. look-back: I checked that `selfheal_pool` builds a per-xdist-worker DATABASE
  before letting any task assume parallel-safe DB tests; it does
  (`tests/tooling/selfheal/conftest.py:23,41-42`), so no task needs an `xdist_group` marker.
- [x] Step 8 Finish: DONE — the Self-verify block is present and complete (simulated the live gate:
  zero `- [ ]`, all eight required gates found); this ledger carries a look-back per step; the
  hand-off `docs/development/handoff/selfheal-f5a.md` is updated to `NEXT: Execute` through
  `dev-hand-off`; the backlog row re-points to the plan; one commit carries plan + ledger +
  hand-off + backlog. look-back: re-read the finish contract before committing — the plan doc and
  the ledger must be staged in a SEPARATE Bash call from the commit, because `require-selfverify.sh`
  blocks a combined `git add … && git commit` while a plan doc is dirty (that shape would hide the
  doc from its own gate).
