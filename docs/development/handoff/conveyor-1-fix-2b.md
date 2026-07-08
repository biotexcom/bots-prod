# Hand-off — conveyor-1-fix-2b (engine & anti-fraud, round 2)

**Backlog row:** `docs/development/backlog.md` → medtrack → "Конвейер-1-fix-2b".
**Design:** `docs/development/plans/2026-07-08-conveyor-1-fix-2b-design.md`.
**Plan:** `docs/development/plans/2026-07-08-conveyor-1-fix-2b-plan.md` (READ FIRST —
the complete 8-task TDD spec; it embeds every file path, code block, run command, and
expected output).

## Checklist
- [x] Design · commit `957d214b`
- [x] Plan · commit `494bdb09`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The engine half of the fix-2 seed: (1) Claude reasoning surfaces → Sonnet 5; (2) per-read
vision routing (passport-quality reads on Claude, bulk analyses/video on Gemini) with
dynamic-order escalation; (3) cross-contact duplicate-file anti-fraud guard
(`REJECTED_DUPLICATE_FOREIGN` + `lab_events` authority + index mig `lab/007`);
(4) sanitation migration `call_bot/022` dropping
`lab_partners.board_topic_id`/`general_topic_id`. Each item carries its OWN acceptance
(plan «Live acceptance» + design §4.1–§4.4).

## LOCKED decisions
- Owner lifted the "after fix-2a deploy" precondition (2026-07-08) — never re-ask.
- Routing key = mime → known-label → surface precedence (design §4.2 fork 1) — NOT
  label-only, NOT a model hint.
- "Foreign" authority = `lab_events(analysis_slotted)` → `lab_sends.contact_id`; the
  seed's `files.contact_id` `contact_by_hash` is SUPERSEDED (false-accusation risk).
  Guard = FIRST gate in `apply_slotting`, before `unreadable`.
- QA assistant stays Opus (owner 2026-06-16; `test_qa_provider_model.py` pin).
- `llm_usage` stays Gemini-only accounted (owner 2026-07-03) — position-independent,
  nothing to change (recorder lives inside `GeminiVisionReader`).
- Constants over literals for models (`MODEL_SONNET`), incl. the `SurfaceConfig.model`
  default.
- Plan-locked (clarify log C1–C11, do not re-open): the two opus-NAMED treatment test
  files keep their filenames (docstrings only); `file_reply` gains an additive third
  param; `ForeignDuplicate` lives in `apps/lab/models/duplicate.py`;
  `document_read_started` moves after file resolution and gains `route`/`rule`/`file_id`;
  both-down escalation axis is provider-keyed; capture attribution adds one
  `repo.get(send_id)` PK fetch; guard line wording ru «⛔ Файл другой девушки» /
  uz «⛔ Boshqa qizning fayli».

## SCOPE of next step (Execute)
Run the plan's 8 tasks in order (1/2/4/7 are [P]-independent; 2→3, 4→5→6; 8 last), one
commit per task, TDD exactly as scripted. Then the plan's «Live acceptance» checklist on
LAB with recorded evidence.

## READ-FIRST
1. The plan — top to bottom BEFORE task 1 (constraints + clarify log C1–C11 carry
   decisions the tasks assume).
2. Design §4.2/§4.3 for intent when a step needs judgment (wording, log lines).
3. `tests/apps/lab/services/conftest.py::make_intake_service` + the stub helpers —
   Task 6's tests build on them; match the REAL `_stub_operator_records_trail`
   signature (flagged inline in Task 6).
4. Memory `reference_dev_plan_gates_and_hook_timing` — Execute-stage hooks (ledger gate,
   stage & commit in SEPARATE Bash calls).

## GOTCHAS
- **The working tree carries the owner's uncommitted TEMP edit**
  (`normalizer_surface.py:131` `MODEL_SONNET`) making exactly 4 tests red (proof:
  `4 failed, 15 passed`, pytest 2026-07-08, twice — Design AND Plan sessions). Task 1
  Step 2's expected red set AFTER flipping the pins is exactly TWO tests
  (doc-reader + lab-operator pins) — the normalizer pins go green against the TEMP edit
  itself. Do NOT revert the edit; Task 1 commits it with the flipped tests in ONE commit.
- The classifier label is fire-and-forget AFTER capture (`capture.py:202`) — routing
  rule 4 (surface fallback) exists because of that race; never "simplify" to label-only.
- The vision fallback fires ONLY on `unreadable` (`document_reader.py:206`) — a
  wrong-but-parseable read does not fall back (accepted for bulk forms, design §4.2).
- Every existing `test_document_reader.py` construction maps `primary=→gemini=`,
  `fallback=→claude=` with UNCHANGED semantics (their records all route Gemini-primary);
  the 8 sites are enumerated in Task 3.
- Lab capture runs with `contact_id=None` today (`lab_intake_service.py:455`); the
  guard's lookup keys on `lab_events`, never `files.contact_id`; historical dev rows
  stay None and only ever SKIP the guard.
- `board_topic_id` grep hits in `topic_group_guard.py` + `apps/lab/features/*/__init__.py`
  are a CONSTRUCTOR PARAM (General thread id) — Task 7 lists them as NOT touched.
- Migration numbering: `call_bot/022` (018 is a gap, 021 taken); the index migration is
  `lab/007` (lab_events lives in the lab namespace). Both DDLs were executed against a
  live PG in ROLLED-BACK transactions at Plan (syntax proven).
- The per-worker test template rebuilds once per pytest SESSION
  (`tests/conftest.py:128-146`) — a new migration applies on the NEXT `pytest` run;
  Task 7 Step 2 uses that to force-enumerate every seed site by a red run.
- The expression index and the lookup SQL must repeat the EXACT expression
  `payload->>'file_id'` (postgres-patterns expression-index rule).
- `pre-mortem` skill invocation conflict is RESOLVED (flag removed, owner-authorized
  2026-07-08) — not Execute-relevant, kept for history.

## NOT DONE / residual (mandatory)
- No code, tests, migrations, or spec edits written this session (Plan writes the plan
  only — by definition).
- The 4 red tests remain red on purpose until Execute Task 1 (evidence above).
- Sonnet quality on LAB-OPERATOR and TREATMENT surfaces is NOT live-verified (only the
  producer dialog is, via the owner's TEMP edit) — Execute's per-item acceptance covers
  it; escape hatch = one-line per-builder revert.
- `others/acceptance/seed_lab.py` post-022 green run needs `run_migrations` to have
  applied 022 on `bots_dev` (one local bot start) — scripted in Task 7 Step 4, not
  provable at Plan.
- Task 6's `_stub_operator_records_trail` call is written against the helper's OBSERVED
  role, its exact signature was not pinned at Plan — the inline note tells the executor
  to match the real signature (adapt the call, not the helper).
- Spec sync (C8 list of 7 spec files) is scripted as Task 8, not yet applied.
- process-observations appended this session: 0 — honest zero (the writing-plans
  conflict candidate is already recorded, row «2026-07-07 fix-2 Plan rule-conflict»).

## NEXT
Execute — invoke `dev-execute` → run
`docs/development/plans/2026-07-08-conveyor-1-fix-2b-plan.md` task-by-task.

## OUT of scope
Fix-3's 8 items (separate phase, AFTER fix-2b per owner 2026-07-08) · QA model ·
manager-card fraud surfacing · passport cross-girl reuse (fix-3 #4) · perceptual
hashing · any deploy (conduit pre-big-bang hold) · `.claude/rules/*`, `CLAUDE.md`,
skills (read-only).
