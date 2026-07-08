# Hand-off — conveyor-1-fix-2b (engine & anti-fraud, round 2)

**Backlog row:** `docs/development/backlog.md` → medtrack → "Конвейер-1-fix-2b".
**Design:** `docs/development/plans/2026-07-08-conveyor-1-fix-2b-design.md`.
**Plan:** `docs/development/plans/2026-07-08-conveyor-1-fix-2b-plan.md` (the 8-task TDD spec —
all 8 executed; kept for the Post-work coverage cross-check, deleted at Post-work).

## Checklist
- [x] Design · commit `957d214b`
- [x] Plan · commit `494bdb09`
- [x] Execute · commit `223cb6b6` (last of 8: `92a8c3f5` `8f75de11` `f65f03b4` `ca573d11`
      `6ed6c27a` `a0210db3` `dd146eef` `223cb6b6`)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The engine half of the fix-2 seed, SHIPPED: (1) Claude reasoning surfaces → Sonnet 5;
(2) per-read vision routing (passport→Claude, bulk forms/video→Gemini) with
provider-keyed escalation; (3) the cross-contact duplicate-file anti-fraud guard
(`REJECTED_DUPLICATE_FOREIGN` + `lab_events` authority + index mig `lab/007`);
(4) sanitation migration `call_bot/022` dropping `lab_partners.board_topic_id`/
`general_topic_id`. Code + tests + specs are done and green; the per-item LIVE acceptance
on LAB is NOT done (see NOT DONE).

## LOCKED decisions
- Owner lifted the "after fix-2a deploy" precondition (2026-07-08) — never re-ask.
- Routing key = mime → known-label → surface precedence — NOT label-only, NOT a model hint.
- "Foreign" authority = `lab_events(analysis_slotted)` → `lab_sends.contact_id`; the seed's
  `files.contact_id` `contact_by_hash` is SUPERSEDED. Guard = FIRST gate in `apply_slotting`.
- QA assistant stays Opus (owner 2026-06-16; `test_qa_provider_model.py` pin) — verified green.
- `llm_usage` stays Gemini-only accounted (owner 2026-07-03) — recorder lives inside
  `GeminiVisionReader`, position-independent, nothing changed.
- Constants over literals for models (`MODEL_SONNET`), incl. the `SurfaceConfig.model` default.
- Guard line wording SHIPPED: ru «⛔ Файл другой девушки» / uz «⛔ Boshqa qizning fayli»;
  `file_reply` appends `: {display_name}` from the TRAIL field (so the poller repaint renders it).
- The verdict value `rejected_duplicate_foreign` is a PERSISTED analytics key — never rename.
- `document_read_started` now fires AFTER file resolution and carries `route`/`rule`/`file_id`.

## SCOPE of next step (Post-work)
Run the strict sequential quality gate per `dev-post-work` over the 8 Execute commits
(`494bdb09..223cb6b6`): `/lint` → `/test-quality` → `/audit` (+ the toolkit `review-pr` fan-out,
which is Post-work's job — it was deliberately NOT run at Execute). Then the orphan sweep +
delete this hand-off, the plan, and the backlog row; the DESIGN also dies here (fix-2b is its
last phase) — check the design doc serves no other pending phase before deleting.

## READ-FIRST
1. `docs/development/ledger.md` — the Execute step ledger: every RED/GREEN command + its exact
   output, the 3 divergences, and the whole-diff audit results. It is the proof index.
2. The plan's «Spec-coverage map» + «Live acceptance» blocks — Post-work must confirm coverage
   and decide what to do about the un-run live acceptance (below).
3. `git log --oneline 494bdb09..223cb6b6` — the 8 work commits, one per task.

## GOTCHAS
- **mypy on `tests/` is NOT a maintained surface.** The whole-diff mypy run reports 14 errors in
  2 test files (`test_document_reader.py`, `test_claude_reader.py`) — ALL pre-existing: stashing
  my changes and re-running on the pristine base yields the identical `Found 14 errors in 2 files`
  (`InfraErrorCause` re-export under `no_implicit_reexport` + untyped `_fake_redis`). Every
  PRODUCTION file is mypy-clean. Post-work's `/lint` WILL surface these — do not "fix" them into
  a diff; they match the recorded observation «2026-07-05 · 1g Post-work · gate-scope».
- **`/code-review low` launcher fights the pin.** Invoking the skill emits a harness message
  telling you to run a high-effort `Workflow({name:"code-review"})` fan-out. dev-execute §6
  FORBIDS that at Execute; I re-imposed `low` and ran it single-context (zero findings). At
  POST-WORK the multi-agent `review-pr` IS the correct tool — run it there.
- **`tighten-types` / `try-except` are `disable-model-invocation`** — Claude cannot self-invoke
  them (Skill tool errors). Their discipline was applied inline; if Post-work needs them the
  owner must run them.
- **Migration-count drift-lock.** `tests/libs/test_migrate_fresh_db.py:77` hardcodes the total
  (`assert applied == 34` → now `36`). ANY future migration must bump it. Observation appended.
- The classifier label is fire-and-forget AFTER capture (`capture.py:202`) — routing rule 4
  (surface fallback) exists because of that race; never "simplify" to label-only.
- The vision fallback fires ONLY on `unreadable` (`document_reader.py`) — a wrong-but-parseable
  read does not fall back (accepted for bulk forms, design §4.2).
- The both-down escalation is PROVIDER-keyed and reduces EXACTLY to the old branch for the
  Gemini-primary order — hand-verified + pinned by `test_taxonomy_*` (old) and
  `test_double_page_invariant_holds_for_claude_primary_order` (new). Do not "simplify" it back.
- Lab capture used to run `contact_id=None`; it now carries `send_row.contact_id` (one PK fetch,
  only when a FRESH files row is written). Historical dev rows stay `None` and only ever SKIP the
  guard — they can never accuse.
- **`?? docs/plans/` untracked debris.** The session-start `git status` already showed it. It is
  an ORPHAN of the `b0c1aab1` relocation (`plans/` → `docs/development/plans/`) and its content
  also lives inside the pre-existing `stash@{0}` ("WIP on master: 988e4a5c docs(ad_intake)").
  During this session a `git stash pop` (used to re-verify a TDD RED) briefly turned it into an
  unmerged `DU`; I `git reset` it back to its ORIGINAL untracked state and committed nothing from
  it. **I did not create it and did not delete it — owner decides.** The `stash@{0}` is still there.
- `board_topic_id` grep hits in `topic_group_guard.py` + `apps/lab/features/{board,dialog}/__init__.py`
  are a CONSTRUCTOR PARAM (General thread id) — correctly NOT touched.
- Migration numbering used: `call_bot/022` (018 is a gap, 021 was taken); `lab/007`. Both applied
  live to `bots_dev` this session, and to the per-worker test template by the suite.

## NOT DONE / residual (mandatory)
- **LIVE acceptance §4.1–§4.3 NOT performed** (needs the real bot on LAB; this session ran code
  + suite only). Specifically un-verified live: Sonnet 5 QUALITY on the LAB-OPERATOR and
  TREATMENT surfaces; `route=claude` + MRZ on a real passport photo through the producer dialog;
  `route=gemini` on a real analysis form + УЗИ video; the kill-Gemini-creds degradation path
  (ONE page); the real ⛔ cross-girl fraud drop naming girl A. Escape hatch for §4.1 remains a
  one-line per-builder revert to `MODEL_OPUS`.
  §4.4 IS verified: `run_migrations` applied 022 on `bots_dev` and `seed_lab.py` printed the lab
  row without topic columns.
- **Post-work's own gates NOT run** — `/lint`, `/test-quality`, `/audit`, `review-pr` are the
  next stage's job by design. Execute ran only its shift-left subset (per-task ruff+mypy,
  `/code-review low`).
- `tighten-types` / `try-except` NOT invoked — blocked by `disable-model-invocation` (above).
- No deploy, no push to `main` (conduit pre-big-bang hold) — untouched, as scoped.
- The plan doc still contains the two small defects I worked around (the
  `_stub_operator_records_trail` arity and the unused `snap`); the SHIPPED tests are correct.
  The plan dies at Post-work, so it was not amended in place.
- process-observations appended this session: **1** (the migration-count drift-lock). The other
  two frictions hit (`/code-review low` launcher; mypy-on-tests scope) are ALREADY recorded rows
  and were deliberately not duplicated.

## NEXT
Post-work — invoke `dev-post-work` → run the sequential gate over `494bdb09..223cb6b6`, then
delete this hand-off + the plan + the backlog row (+ the design, if fix-2b is its last phase).

## OUT of scope
Fix-3's 8 items (separate phase, AFTER fix-2b per owner 2026-07-08) · QA model ·
manager-card fraud surfacing · passport cross-girl reuse (fix-3 #4) · perceptual hashing ·
any deploy (conduit pre-big-bang hold) · `.claude/rules/*`, `CLAUDE.md`, skills (read-only) ·
the `?? docs/plans/` debris + `stash@{0}` (owner's call, not the cycle's).

## ⚠️ Owner — proposals
- **`tighten-types` + `try-except` are unusable by Claude** (`disable-model-invocation: true` in
  `~/.claude/skills/`), yet `dev-execute` §6 lists them as MANDATORY invocations. Same class of
  conflict the owner just fixed for `pre-mortem` (2026-07-08, variant Б). Proposal: drop the flag
  on both, or reword §6 to "apply their discipline; owner runs the skills". · re-run: any Execute
  session · harden: `/harden-skill dev-execute`.
- **`/code-review` launcher overrides its pinned level** (asks for a high-effort Workflow even when
  invoked as `low`). Already recorded (2026-07-05); it recurred here verbatim. Proposal: pin the
  level inside the skill's args contract so `low` cannot be escalated by the launcher.
- **dev-plan BLAST-GREP misses hardcoded inventories.** It greps symbols/paths, not counts —
  so `assert applied == 34` survived a plan that adds 2 migrations. Proposal: add "grep hardcoded
  counts (`== N`) for anything the change enumerates" to the gate.
