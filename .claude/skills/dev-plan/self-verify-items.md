# dev-plan §6 self-verify items — the gate checklist

Loaded from `SKILL.md` §6 at the Plan self-verify step. Nineteen items, CONSISTENCY through
LINT-FORECAST — work every one against the finished plan; each produces one line of the plan's
`## Self-verify (gate — Plan)` block (`- [x] NAME: PASS — <proof>` or `- [N/A] NAME: N/A — <reason>`).

- CONSISTENCY: every design decision → a task; terminology matches the design + existing code.
- SELF-CONSISTENCY (intra-section): re-read each section against ITSELF, not just against the
  design, and answer all three explicitly — (a) does every Global-constraint / invariant this
  plan states map to at least one NAMED task step that actually realizes it? (live miss: the
  constraint «capture failure NEVER raises into the answer path» was stated while every task
  left the awaited `find_or_create` on the reply path unwrapped — nothing implemented the
  constraint it named); (b) does any verbatim «copy this exactly» snippet that iterates a
  tracked resource set cover the FULL set, not the subset the author had in mind? (live miss: a
  `drain()` snippet joined only registered handles while `register=False` handles existed, so
  the copied code silently dropped them); (c) is every hand-written expected SEQUENCE (turns,
  events, rows) DERIVED by counting the flow the SAME section describes, never eyeballed? (live
  miss: 4 turns asserted for a flow the same section described as 3 sends = 6 turns — the
  number was never recomputed from the prose next to it). A section that cannot answer all
  three is not self-consistent even if it matches the design.
- COMPLETENESS: coverage map has no orphans; every branch / error has a task + test; nothing open.
- GRANULARITY: each task independently testable + reviewer-rejectable; no mega-step; no placeholder.
- DEPENDENCY: topological order valid; every `[P]` truly independent; two-deploy migrations split.
  A task that RESOLVES a DI container depends on EVERYTHING its providers' constructors read
  at `__init__` (brain bundles, config files, any disk path) — a constructor fails loud on a
  missing file before any logic runs (repair 89: `ClaudeProcessManager.__init__` reads its
  brain bundle eagerly). Such a task is NEVER `[P]` against tasks creating those inputs.
- TESTABILITY: each task states exact test + run cmd + expected output; tests pin the requirement.
- CONTINUITY-WIRING: every continuity/concurrency predicate the plan specifies (session-store
  key, queue-empty, lock/lease) has ONE task with a deterministic wiring test against the REAL
  substrate, stubbing ONLY the outermost transport — mocked-substrate unit tests never
  substitute (retro 2026-07-18 §12: two wrong predicates passed all 17 mocked unit tests).
- FRESH-EXECUTOR: a zero-context engineer could follow it without a question.
- SAFETY: each risky task has a rollback; irreversible actions flagged for a human checkpoint.
- RELOCATIONS: every moved/renamed path was grepped repo-wide (§3) and EVERY hit has a repoint
  task — no test/fixture/drift-lock/config left pointing at an old path.
- OBSERVABILITY: every new/changed path emits VERBOSE structured events — start / each step /
  decision / complete / fail, with a correlating id; INFO on prod, full payloads at DEBUG — so a dev
  can reconstruct a run on BOTH prod and dev and pinpoint a failure. «Много логинга не бывает»
  (`structured-logging` / `logging.md`).
- ERROR-SURFACING: every prod-reachable error path forwards to the Telegram error topic
  (`logger.error` → `TelegramErrorHandler`); a tool running OUTSIDE the bot process attaches the
  handler itself. No silent failure; a bilingual user-facing fallback where a user is waiting
  (`error-handling.md` §3 / `logging.md` §5).
- GROUND-TRUTH: the §3 External-API ledger is filled for EVERY named dep, each line proven + cited
  per the §2 LAW (whole surface, not happy-path); deferrals carry the explicit
  "unverifiable-at-Plan" flag. Every internal-codebase fact a task's correctness DEPENDS on (a key
  name, a signature, an existing behaviour) is read from the code at Plan time and carries its
  file:line (proven: a plan asserted `data_key="manager"`; the code said `"trainee"` — caught only
  at E2E). A "verified at installed source" claim covers EXACTLY the symbol that was READ — the
  ledger row names the exact attribute/expression the plan's own code or test will TOUCH, not the
  surrounding logic (live miss: a drift-lock asserted `dp.fsm_strategy`; aiogram 3.29.1 stores it
  at `dp.fsm.strategy` — the verification had read `apply_strategy`'s branch logic instead,
  costing a RED-for-the-wrong-reason cycle plus a plan amendment). Any probe EXPRESSION the plan
  pins (a predicate over a live queue / DB / Redis structure) is validated against THAT live
  structure, because unit tests that mock the executor never run it (live miss:
  `queue.size(key) > 0` pinned as the rebuild probe, semantically wrong under peek-then-commit,
  caught only by the E2E after 17 green mocked unit tests). Settled is not verified: a LOCKED
  external-API limit carried without a cited source is tagged "claim — verify at Design", never
  restated as a constraint.
- CROSS-REFS: after the FINAL task numbering, grep the finished doc for EVERY internal
  pointer (`Task N`, `§N`, clarify-log ids) and verify each one points at the intended
  target. Renumbering tasks mid-writing leaves stale pointers that send the executor into
  the WRONG task (proven conduit-1c Plan 2026-07-04: 11 stale `Task N` refs survived the
  first self-verify pass).
- RED-FIXTURES: every TDD fixture the plan claims will FAIL against EXISTING behaviour is
  PROVEN red by actually RUNNING a probe against the live code at Plan time (a one-liner
  `uv run python` / targeted pytest). "New module → ImportError" cases are exempt
  (trivially red). An already-green "failing" fixture teaches the executor a false lesson
  and voids the TDD step (proven same day: the parser-recovery fixtures already passed).
- PATH-PIN: every path the plan cites (source, test, doc, fixture) is verified to EXIST
  (`ls`/glob) OR explicitly marked «created by Task N». Unpinned paths send the executor
  guessing (proven conduit-1c Plan 2026-07-04: 3 unpinned paths survived the first pass).
- BLAST-GREP: any task that adds a DI dependency or changes a container graph enumerates ALL
  construction sites found by grep (`make_async_container`, container test fixtures) — every
  site gets a task line (proven conduit-1b Execute discovery C3b: two un-enumerated container
  test files raised `GraphMissingFactoryError`). ALSO: (a) grep the hardcoded counts /
  inventories the change invalidates (`applied ==`, `== <N>`, enumerated lists in drift-locks)
  — a migration-adding plan MUST name the fresh-DB count test
  (`tests/libs/test_migrate_fresh_db.py:77`, `applied == 36` as of 2026-07-12); (b) a migration
  FK'ing a table from ANOTHER namespace carries an apply-order proof against a fresh DB
  (namespace order is pinned in `db/migrate.py`); (c) any addition to a ban-/scope-list
  (drift-lock `_SCOPE` tuples etc.) is cross-checked against the plan's OWN spec for that
  file — a plan that bans what it mandates is a self-contradiction; (d) SHRINK-ONLY
  RATCHETS: a task adding a function parameter, a `container.get(`, or any lint suppression
  is checked against the ratchets — `test_noqa_counts_do_not_grow`
  (`tests/tooling/dry/test_size_ratchets.py`: no NEW `# noqa` of a ratcheted family — an
  over-cap signature is resolved by extraction / param-bundling IN THE PLAN, never a
  suppression) and `test_no_container_get_in_business_code`
  (`tests/test_rule_guards_drift.py`: per-file `container.get` pins; a capped handler gains
  a dep via `FromDishka` under the handlers.md cap, or not at all); (e) BOUNDARY GUARDS:
  for EVERY package a task touches, grep `tests/` for its guard tests — transport locks
  (e.g. `tests/apps/lab/test_no_direct_group_io.py`: every lab group send/edit rides
  `GroupSender`), import-narrowness locks (`tests/libs/doctor_link/test_port_boundary.py`),
  enum-iteration pins (any test iterating an enum the plan extends — a brain contract that
  must not name the new member yet needs a scoping step), and property tests pinning the
  EXACT behaviour a task changes (a mutant-kill pin is a deliberate contract — the plan
  names its rewrite) — every hit gets an update/scoping step in the SAME task (proven fix-2
  Execute 2026-07-24: five un-enumerated ratchet/guard collisions, each a
  stop→amend-plan→amend-code cycle — commits `58746ced` `95e12591` `fdc18284` `2a5e6bff` `285cc036`).
- REUSE-CATALOG: the §3 catalog-check line exists, names the `cards-*.md` files read AND the
  nearest components (or states the reuse).
- LINT-FORECAST: answered with NUMBERS, never adjectives — (1) every code block the plan hands
  to Execute, INCLUDING test helpers/fixtures, carries EXACT typed signatures (that is where the
  mypy debt piles up, and the owner has twice declined an end-of-Execute lint gate, so the lever
  is upstream at Plan); (2) for every EXISTING function a task GROWS, the plan reads that
  function's CURRENT ruff counters — statements against the PLR0915 cap (50) and branches against
  the PLR0912 cap (12) — and states the task's POST-task number for each, because
  `tests/tooling/dry/test_size_ratchets.py::test_noqa_counts_do_not_grow` forbids suppressing a
  breach with `# noqa`; a forecast breach is resolved by an EXTRACTION task written INTO THE PLAN
  now, never an Execute-time amendment (live: `_run_send_to_lab` hit 51 statements at T5 and
  `_run_reschedule_send` hit 14 branches at T10 — ~20 min lost plus two plan amendments — after a
  self-verify BLAST-GREP had already asserted the phase adds no noqa).
