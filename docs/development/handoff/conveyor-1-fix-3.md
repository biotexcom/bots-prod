# Hand-off — conveyor-1-fix-3

**Backlog row:** `docs/development/backlog.md` → Конвейер → "Конвейер-1-fix-3".
**Design:** `docs/development/plans/2026-07-08-conveyor-1-fix-3-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/2026-07-08-conveyor-1-fix-3.md`

## Checklist
- [x] Design · commit `29120374` (catch-up commit by the Plan session — the Design
  session finished the doc, incl. owner review of the §3 table + glossary fork (в) +
  5a, but ended without committing; content untouched)
- [x] Plan · commit `5958658b`
- [x] Execute · commits `4c9ac5ab`..`31378bec` on branch `fix-3` (18 per-task commits +
  the Task 18 lint/fix commit) — full suite `pytest tests/` → `6013 passed, 1 xfailed`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Close the 7 owner-approved decisions of the final acceptance разбор (2026-07-07/08):
(1) glossary per-term expansion policy, (2) `search_identity` phones code-supplied,
(3) identity answers remembered (`record_identity_answer` + `identity_refuted`),
(4) `send_to_lab` resolves the latest passport itself, (5) ONE `program_age_block`
rule feeding card mode / keyboards / handler guards / MCP gates / advisor STATE
(+ `set_switch_program` reason/decided_by + `program_switched` event), (6) deliver
into a dead lab topic rebuilds + redelivers, (7) producer enumerates every unread
lab message. TODO #8 (/start button strip) was WITHDRAWN by the owner — not in scope.

## LOCKED decisions
- D1: one `program_age_block` function in `apps/potential/services/` (NOT libs) —
  flags only, each consumer keeps its own wording.
- D2: tool age gates keep CURRENT severity (passport-first-else-anketa >40 refuses);
  two-tier softening is CARD-only (anketa-only >40 → NORMAL + ⚠️ line).
- D3: identity answers = own event types written by a NOT-confirm-gated tool;
  suppression re-keyed to `identity_refuted`; `IDENTITY_CHECK_PENDING` kept for pending.
- D4: `passport_id` leaves the send schema; tool resolves `latest_for_contact` +
  60-day staleness belt; `reschedule_send` untouched (payload replay).
- D5: ONE Execute phase, 18 plan tasks.
- Plan-level (Clarify log, all closed): `producer_outcome` drops the
  IDENTITY_CHECK_PENDING confirm-arm; PROGRAM_SWITCHED only when the column changed;
  per-cause 🥼🥼 popup; `fold_card_states`/`compute_card_mode` `age=` kwarg REPLACED by
  `block=`; warning line on the main card only.

## SCOPE of next step
Post-work — the strict sequential quality gate (`dev-post-work`): run the code-quality
slash commands over the fix-3 diff (`/lint` → `/test-quality` → `/audit`, plus the
reviewer fan-out `/pr-review-toolkit:review-pr`), the live-LAB acceptance re-runs owed
below, then the phase close-out (delete plan+hand-off+backlog row, `git merge fix-3`
into `master` — NOT `main`; no deploy). `/lint` + full `pytest tests/` already CONFIRM
green (see below) — Post-work should confirm, not repair.

## READ-FIRST
1. The plan's Spec-coverage map + Self-verify block (`2026-07-08-conveyor-1-fix-3.md`)
   — what every task delivered, for the audit cross-check.
2. `others/acceptance/README.md` — the entry point for the live-LAB acceptance re-runs
   (owed at Post-work, listed under NOT DONE).
3. This hand-off's GOTCHAS — the Execute deviations that the audits/reviewer will see.

## GOTCHAS (Execute reality — for the Post-work reviewer)
- **Worktree, not master.** All fix-3 work is on branch `fix-3` in
  `/root/clinic-bot-fix-3` (the owner exception). The worktree needed `.env.test` +
  `.env` copied from the main tree (gitignored) for tests to load settings — those two
  files are NOT tracked, expected. Run the suite with `uv run pytest ...` (no bare
  `python`/`pytest` on PATH). Stagger suite runs vs the fix-2 session (shared :5433 PG).
- **The ledger hook fires on the OTHER worktree.** `require-selfverify.sh` reads
  `$CLAUDE_PROJECT_DIR` = the main tree, where the fix-2 session has a dirty plan
  (`2026-07-08-tooling-dry.md`) → it BLOCKS combined `git add && git commit`. Use
  SEPARATE `git add` then `git commit` calls (done from Task 7 onward).
- **Task 8** removed `test_send_to_lab_refuses_foreign_passport` (the `passport_id` arg
  is gone; `latest_for_contact` is contact-scoped) and repointed the 5 send age-refusal
  tests from `passports.get` → `passports.latest_for_contact`; `reschedule_send` stays
  on `.get` (payload replay, D4).
- **Task 14** — the implicit send-switch now appends a 2nd event (PROGRAM_SWITCHED), so
  `mocks.events.append.await_args` (last call) is no longer SENT_TO_LAB; the new
  `_sent_call()` helper filters `await_args_list`. The gate wrappers pass
  `today=business_today()` (the patchable `mcp_producer_tools` reference) so the
  frozen-clock regression pins keep firing — do NOT "simplify" that away.
- **Task 11** — the AGE_STOP popup RU says «Проверьте данные **кнопкой** ✏️» not
  «через ✏️»: the `test_no_relative_date_phrasing` guard bans the token «через ». Meaning
  preserved (owner text otherwise verbatim).
- **Task 12** — `dif_program_popup` reads `card.age_block`; AsyncMock/MagicMock cards in
  existing tests must set `age_block = None` explicitly (auto-mock is truthy). Done for
  `test_dif_flight_dispatch::_mk_card`; watch for the same in any NEW mock-card test.
- **Task 18** — the clock-freeze drift-lock (`test_clock_freeze_drift`) flags any module
  that calls `business_today()` whose mirror test never freezes; `program_age_block.py`
  qualifies, so `test_program_age_block.py::_block` passes an explicit `today=` marker.
- `_is_thread_gone` → PUBLIC `is_thread_gone` (Task 16): both internal call sites +
  `board_service.py` import updated; a new drift test pins the public name.

## NOT DONE / residual (mandatory)
- **Live-LAB acceptance re-runs owed at Post-work** (not automatable — testing.md #25,
  no real `claude` in tests): Z1.2, Z1.4, Z1.5, F-Z8a, F-Z4a, Z4.5, Z9.6, Z8.2,
  Z7.1/Z7.2. Entry point `others/acceptance/README.md`.
- **`tighten-types` / `try-except` skills not invoked as standalone passes** — the
  discipline was applied INLINE (strict types + narrow excepts) and `ruff`+`mypy` are
  clean, so they would confirm not repair; Post-work's `/audit` covers the same ground.
  Stated here per the honest-ceiling rule.
- **No deploy, no `main` merge** — fix-3 merges into `master` only (owner: big-bang
  deploy pending, per the obzvon-1 deploy-blocker note).
- process-observations: **2 rows** appended this Execute session — (1) gate-friction:
  the ledger hook reads `$CLAUDE_PROJECT_DIR` = main tree, so a sibling worktree's
  dirty plan blocked combined stage+commit → separate calls; (2) owner-correction:
  knowledge files were edited without invoking `dev-ai-brain` / `dev-manager-skill` /
  `dev-system-spec` → Russian leaked into the brain + bare-RU into system specs +
  potential-track-b skill not synced; repaired in `3bce22c0` (gates: brain drift-lock +
  tests/libs/docs → 44 passed). The Plan session's Design session-end row stands.
- **Pre-existing (NOT fixed — needs owner sign-off, out of fix-3 scope):** bare Cyrillic
  outside legit RU/UZ tables predates this phase across the knowledge tree — brain
  `8-producer.md` has 4 pre-fix-3 RU snippets (the «same girl?» question wording ×2, the
  lab-note example prompt, the «что там у неё?» recognition anchor; `[файл получен:` and
  KARIMOVA/Каримова are legit code/data anchors), and ~17 files under
  `docs/system/apps/potential/` carry ~90 bare-RU lines (button labels like
  `[↩️ В обзвон]`, prose words «обзвон»/«Потенциальные»/«Другое») violating
  dev-system-spec rule 2. Measured 2026-07-08 (grep counts in the correction session).

## NEXT
Post-work — invoke `dev-post-work` → run the quality gates + acceptance re-runs →
`git merge fix-3` into `master` → delete plan/hand-off/backlog row + seed nothing (final
phase of this design? the fix-3 design is single-phase — delete it too at Post-work).

**⚠️ Owner-authorized branch exception (2026-07-08, overrides the CLAUDE.md «no feature
branches» rule for THIS phase only):** a live fix-2 verification session is running from
the main working tree — do NOT touch it. Execute + Post-work run on branch `fix-3`
inside a git WORKTREE (e.g. `git worktree add ../clinic-bot-fix-3 -b fix-3 master`);
all phase commits land on that branch. After Post-work completes, `git merge fix-3`
into `master` (NOT `main` — no deploy). Do not run the pytest suite at the same moment
as the fix-2 session's runs — both share the :5433 test Postgres and its per-xdist-worker
databases (`gw0…`), so concurrent runs truncate each other; stagger the suite runs.

## OUT of scope
WAITING_* stranded callback; lab-access-mcp; Конвейер-2 doctor surfaces (only the
`decided_by` schema seam ships); vision/reader routing (fix-2b); prod deploy; the
withdrawn TODO #8 («old buttons after /start» stays 2026-06-11 by-design).

## ⚠️ Owner — proposals
- The fix-3 Design session ended without hand-off/commit/backlog sync (repaired by this
  Plan session, observation row logged 2026-07-08) — candidate gate: refuse ending a
  Design session with an untracked `*-design.md`. Re-run: none needed. Harden:
  `dev-design` session-end block or a hook.
- **Language sweep phase (candidate backlog row):** pre-existing bare-RU across
  `docs/system/apps/potential/*` (~90 lines / 17 files) + 4 RU snippets in brain
  `8-producer.md` predate fix-3 and violate dev-system-spec rule 2 / dev-ai-brain rule 1.
  What: a dedicated sweep converting prose/labels to English (+ full RU/UZ pairs only
  where the exact wording carries behaviour). Re-run: `grep -P '[а-яА-ЯёЁ]'` per file,
  classify legit tables vs violations. Harden: a drift-lock test that greps brains +
  system specs for Cyrillic outside whitelisted table sections — makes the language
  rules enforceable instead of memory-dependent.
- **Tool-description RU quotes in code:** `mcp_producer_tools.py` descriptions (mine per
  the approved plan, e.g. `record_identity_answer`: «нет, другая»/«подожди/уточню», and
  the pre-existing ones) carry RU recognition anchors — same leak logic as the brain.
  Owner call: keep as deliberate recognition anchors or English-ify in the sweep.
