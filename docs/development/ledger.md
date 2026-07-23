# Ledger — selfheal-ф5 (CLAUDE.md rewrite) · Plan session (2026-07-23)

Stage: Plan. Work commit: `404d1248` (the plan doc + probe kpi refresh).
(ф4's Post-work ledger is in git history at `f0207f7e`.)

## Step ledger
- [x] Step 1: DONE — read IN FULL: hand-off `docs/development/handoff/selfheal.md`, the design
  (all 413 lines), current `CLAUDE.md` (85 lines, headings pinned by `grep -n`), `process.md`,
  `selfheal.md`, `agent-models.md`, `rules-gate.sh`, `battery-c.sh` (rules-gate cases 1–8b),
  `tests/test_selfheal_guards.py`, `docs/system/tooling/selfheal.md`,
  `harden-skill/claude-md.md`, backlog. look-back: re-checked the §I file-deaths were not ф5 work
  — they shipped at ф4 (`_DEAD` tuple in the guard file); nothing skipped.
- [x] Step 2: DONE — skills READ: `python-idioms`, `python-testing-strategies` (project auto-mode
  overrides its strict default — noted in plan), `error-handling-patterns`,
  `structured-logging` (no runtime path created — N/A in application, still read),
  `dry`, `superpowers:writing-plans`, `harden-skill/claude-md.md`. SKIPPED with proof (file map =
  markdown + one test file + one bash battery): `test-quality`, `python-layered-architecture`,
  `python-design-patterns`, `async-python-patterns`, `telegram-features`, `postgres-patterns`,
  `redis-patterns`, `fastapi-patterns`, `docker-patterns`, `docker-networking-images`,
  `python-performance`; `context7` N/A (no library named). look-back: the four always-read skills
  were loaded via the Skill tool this session, not recalled from memory.
- [x] Step 3: DONE — External-API ledger deps verified: Claude Code compaction mechanics —
  `code.claude.com/docs/en/context-window` + `/docs/en/memory` fetched 2026-07-23 (no
  "# Compact instructions" official mechanism → provenance corrected, repair 132);
  `/prove-pure-move` md-mode contract — command source read; `rules-gate.sh` contract — source
  read (line 25 filter, promise-word set, both escapes); journal CLI — live consumer-shape probe
  (repairs 132/133 written). Catalog: 4 dry card shards + `dry-registry.md` read; reuse probe
  RE-RUN with the ф5 concepts (no estate-maintenance neighbour). look-back: probes ran in the
  consumer's shape where one exists; battery case 9 is T3's own probe by design.
- [x] Step 4: DONE — design completeness re-review: D4 budget line superseded by the owner-locked
  2026-07-22 correction (plan clarify 4); D28 "official mechanism" claim stale (repair 132);
  doors table lacks a Commands row vs D19 (repair 133); the hand-off's «settle door mechanics
  with the owner at Plan» fulfilled — owner answered in chat 2026-07-23: 1а (rules-gate door),
  2а (split sign-off), 3 (doors table is the governance home). look-back: clarify log ends with
  nothing open; no design flaw requiring a return to Design.
- [x] Step 5: DONE — plan written:
  `docs/development/plans/2026-07-23-selfheal-f5-plan.md` (574 lines: block map, citation
  inventory, 6 TDD tasks with full draft texts, coverage map). look-back: placeholder grep clean;
  every rules-staging task also stages the guard test (rules-gate law honoured per task).
- [x] Step 6: DONE — `## Self-verify (gate — Plan)` block appended, 16 items PASS/N/A including
  all eight named gates; RED fixtures proven by live probes (3 stale-citation hits; 85 lines +
  no compact section). look-back: cross-ref grep run (T1–T6 all defined and pointed correctly);
  BLAST re-check — `seed_estate` keys CLAUDE.md by path, unaffected by the rewrite.
- [x] Step 7: DONE — test scope = `pytest tests/` (testing.md §1), named in Global constraints and
  every task's steps. look-back: no enumerated subset presented as "the" command anywhere.
- [x] Step 8: DONE — this ledger; hand-off Plan row ticked with work commit `404d1248`; backlog
  row → NEXT: Execute; journaled observations this session: 2 (repairs 132, 133). look-back:
  hash written AFTER the work commit per the hash rule; backlog and hand-off synced together.
