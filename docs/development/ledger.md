# Ledger — conveyor-2-fix-4 · Plan session RE-RUN on Opus 5 (2026-07-25)

Stage: Plan for fix-4 «doctor delivery & cards» (`dev-plan`), **re-run**. The
first Plan pass (`bcb9242d`) was authored on `claude-sonnet-5`, which violates
the owner's stage-model policy of 2026-07-25 (Design + Plan + Execute → Opus 5).
The owner asked for verification, then a rewrite. Verification method + evidence
are in the session report; the plan's own §0 records what the rewrite changed.
Main checkout on `master`, no worktree (single active session).

## Step ledger

- [x] Step 1: DONE — read in full, before touching the prior draft: the design
  (`2026-07-24-conveyor-2-fix-design.md` §§1-7), the FULL acceptance ledger
  (`others/acceptance/conveyor-2/conveyor-2-fix.md`, all 1921 lines in five
  reads — not only the fix-4 entries, so the reconciliation chain F2-59 →
  F2-65 → F2-67 → F2-68 was read in its own order), the hand-off, the backlog,
  and the source: `apps/doctor/services/board_service.py` (1510 lines, in
  full), `delivery.py`, `models/{snapshot,enums}.py`,
  `features/board/{render,templates,card_ops}.py`, `adapters/doctor_link.py`,
  `libs/doctor_link/__init__.py`, `libs/lab_link/__init__.py`,
  `libs/telegram/{board_card,media_albums}.py`,
  `apps/lab/adapters/collected_set.py`, `apps/lab/features/board/panels.py`,
  `apps/potential/.../verdict_plan_hint.py`.
  look-back: I deliberately read the CODE before the prior draft, so my model
  of the system was formed independently and could not inherit its anchors.
  That ordering is what surfaced the F2-58 error (§0.1) — reading the prior
  draft first would have made its "no data source" claim the default. What I
  missed on the first pass and caught later: the lab's already-shipped
  `checklist_blocks`/`card_caption`, found only by the §6 gate's own grep.

- [x] Step 2: DONE — skill audit. READ IN FULL this session:
  `error-handling-patterns`, `structured-logging`, `python-testing-strategies`,
  `python-idioms` (§§1-4 full, remainder skimmed for the anti-pattern table).
  Consulted for a specific fact: `telegram-features` (album/caption limits —
  the binding numbers were then proven against repo constants + the installed
  package rather than taken from the skill). N/A with proof, not laziness:
  `postgres-patterns` (no task touches SQL — every new field is additive
  jsonb; the falsifiable proof is `tests/libs/test_migrate_fresh_db.py:77`
  `applied == 48`, cited in the plan), `async-python-patterns` (no task adds a
  background task or watchman — checked task by task), `redis-patterns`,
  `fastapi-patterns`, `docker-patterns`, `python-performance`. SKIPPED per the
  skill's own carve-out: `tighten-types`, `try-except` (Execute-time audits).
  `dry`: all six shards read.
  look-back: reading the two global skills surfaced TWO stale-global-vs-project
  conflicts I recorded rather than silently resolving — `structured-logging`
  says "no PII" where `logging.md` §2 deliberately logs it, and
  `python-testing-strategies` documents `asyncio_mode="strict"` + Supabase
  where this repo is `auto` + asyncpg. Both are written into the plan's audit
  trail with the project rule winning, and surfaced to the owner as findings.

- [x] Step 3: DONE — best-solution + reuse study. **External-API ledger** (plan
  §3) proven per dep, not recalled: `aiogram` **3.29.1** and
  `FSInputFile(path, filename=None, chunk_size=65536)` via
  `inspect.signature` on the installed package; the album/caption limits
  (2–10 items, **1024-char caption**, no `reply_markup` on an album) via the
  repo's own pinned constants (`libs/telegram/dm_files.py:31`,
  `libs/flows/group_confirm.py:40`, `libs/flows/brain_dialog.py:84`,
  `tests/mock_server/validators.py:23`, `board_service.py:100`) plus the
  owner's live ПРОБЫ 1–7; `BlobStore` by re-reading its two existing call
  sites. **Reuse:** all six dry shards read; probe re-run for the four
  genuinely new concepts (caption overflow, category grouping, crosscheck,
  twin recreate) — output quoted in plan §2.6, build-new honest for all four.
  look-back: the caption-limit verification is what produced the plan's
  biggest single addition (Task 12). I went looking for the limit because the
  new summaries are long, not because anything told me to — the prior draft
  never asked the question. What I did twice: measured the panel item counts
  twice (once by grep, once by importing `PANEL_ITEMS`) — the second was worth
  it, it corrected 34 → 35/37/12 and confirmed the owner's «28 позиций».

- [x] Step 4: DONE — design re-review for completeness. Walked design §4.4's
  twelve items against the ledger's own text and the code. Gaps closed at Plan
  rather than deferred: the doctor status-line vocabulary does not exist (F2-60
  §5 — authored in plan §2.2); the three-block checklist does not exist on the
  doctor side (§3 — Task 2, mirroring the lab); `PanelItem` has no category
  (F2-55-доп-2 — the full map authored in plan §2.3); the анкета is unparsed,
  so its digest and four of the eight F2-58 checks have no data source (plan
  §2.4). No design hole found — every gap was a Plan-level under-specification,
  so no return to Design was warranted.
  look-back: I checked whether the F2-58 finding was a DESIGN hole (which would
  mean stopping and returning to Design per the skill) and concluded it is not
  — the design says "8 corpus-backed checks" and delegates the split to Plan;
  the owner's decision is only needed for whether to BUILD the missing data
  path, which is a scope question for him, not a design contradiction.

- [x] Step 5: DONE — plan written to
  `docs/development/plans/2026-07-24-conveyor-2-fix-4-plan.md` (~1900 lines,
  replacing the Sonnet draft at the same path). 16 tasks, dependency-ordered,
  each with exact files, full signatures, RED/GREEN steps with run commands and
  expected outcomes, Definition of Done, logging and rollback. Per rider R1
  every RU/UZ string the phase owes is written verbatim (§2.2 status lines,
  §2.3 category map, Tasks 13/14 caption shapes) so Execute never authors
  wording.
  look-back: I split the prior draft's 15 tasks into 16 by promoting the
  caption-length rule to its own task — it is a transport-level mechanism that
  two other tasks depend on, and burying it inside a formatting task would have
  let Execute skip it.

- [x] Step 6: DONE — self-verify gate run, all 16 items PASS/N-A, block appended
  to the plan. **The gate found one real omission in my own draft** (recorded
  in the REUSE-CATALOG line, not hidden): I proposed a doctor `checklist_blocks`
  without noticing fix-3 already shipped the identical rule on the lab side
  (`apps/lab/features/board/intake_render.py:146-155`) and that its
  `card_caption` already solves caption budgeting. Fixed in three places —
  §2.6's table, Task 2's interface (MIRROR + anti-drift test), Task 12's
  explicit "why the doctor SPLITS where the lab SHORTENS". Also fixed: one
  code snippet at 94 columns (over the 88 lint budget) rewritten to a type alias.
  look-back: the gate earned its keep — that omission would have shipped a
  silent second implementation of a rule the lab already owns. The lesson for
  next time is that a grep for the FUNCTION NAME I intend to create is a cheap
  pre-flight check I did not run until the gate forced it.

- [x] Step 7: DONE — test scope confirmed: `pytest tests/` is the one canonical
  command (testing.md §1); per-task narrow `-k` runs are named for the
  edit-run loop only, and every task's regression step widens to a subtree.
  look-back: verified the per-task commands name real files — three are marked
  "created by this task" (`test_card_ops.py`, `test_analysis_categories.py`,
  `test_crosscheck.py`), each confirmed absent today via `find`.

- [x] Step 8: DONE — this ledger, then the hand-off update (`NEXT: Execute`),
  the backlog row, and the finish commit.
  look-back: the hand-off's GOTCHAS from the Sonnet session were re-checked
  against this plan rather than copied — the ones that survive are carried,
  the ones this rewrite invalidates (the F2-58 "checks 4/5 NOT DONE" line and
  the "15 tasks" count) are corrected in place.

## Closing round — owner review of the written plan (same session)

The owner reviewed the finished plan in chat and cut scope. Recorded here because
the plan's own §0 explains WHAT changed, not WHY the review found it.

- **F2-58 collapsed from 3 shipping checks to 1.** IUD cancelled («ни то и не
  другое не писать ни спираль ни кесарево») despite being proven implementable
  on live protocols; the blank-date checks cancelled because **I had misread the
  ledger row that justified them** — its cited live case 758643 is the doctor
  catching a contradiction in the girl's BIRTH dates written on the paper
  questionnaire, nothing to do with lab form dates. I planned from the row's
  left-hand label without opening the case it cited.
- **Questionnaire parsing cancelled outright** («удали 6 фикс … и вообще забудь
  за анкету»), so F2-58 checks 2/3/4/7 and the hard-facts digest are CLOSED, not
  deferred. The `conveyor-2-fix-6` backlog row created earlier this session was
  deleted (`97dab51c`).
- **Consequence:** the separate crosscheck task was deleted, plan is 15 tasks
  (`97b93341`). The single survivor is two warning lines inside Task 14.
- **Language defect fixed** (`6456ab0c`): the plan's own prose used Russian
  domain nouns inside English sentences. 211 Cyrillic lines → 184; what stays is
  only what CLAUDE.md exempts (user-facing `_t(ru, uz)` strings, the category
  table, the owner's «verbatim» quotes, ledger grep keys).
- **Process defect, mine:** four backlog edits followed a single «запишешь как
  фикс 6». One instruction is not a licence for a batch — the owner's standing
  rule is one artefact per «делай». Those commits are moot now (the row is gone),
  but the habit is the finding.

## Self-heal observation

The stage-model policy (`memory: project_stage_model_split_opus5`, owner
2026-07-25) has **no mechanical guard**: the Sonnet Plan session ran a full
stage on the wrong model and nothing noticed — not a hook, not a gate, not the
hand-off. It was caught only because the owner asked. A `SessionStart` check
that compares the resolved model against the stage named in the phase hand-off's
`NEXT:` line would have blocked it in one line of output. Hooks are the owner's
button (`selfheal.md` doors table), so this is a PROPOSAL, journalled here and
surfaced in the session report — not applied.
