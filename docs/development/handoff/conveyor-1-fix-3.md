# Hand-off — conveyor-1-fix-3

**Backlog row:** `docs/development/backlog.md` → Конвейер → "Конвейер-1-fix-3".
**Design:** `docs/development/plans/2026-07-08-conveyor-1-fix-3-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/2026-07-08-conveyor-1-fix-3.md`

## Checklist
- [x] Design · commit `29120374` (catch-up commit by the Plan session — the Design
  session finished the doc, incl. owner review of the §3 table + glossary fork (в) +
  5a, but ended without committing; content untouched)
- [x] Plan · commit `5958658b`
- [ ] Execute · commit `<hash>`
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
Execute the plan task-by-task (18 tasks, TDD, one commit each). Files are enumerated
per task; biggest cluster = item 5 (Tasks 9–15). Brain files edited: `2-glossary.md`,
`8-producer.md` (4 sections). No migrations, no deploy, no new deps.

## READ-FIRST
1. The plan (`2026-07-08-conveyor-1-fix-3.md`) — every task carries its failing tests,
   run commands and exact code; follow it verbatim.
2. The design §4 for the WHY behind any task that feels odd (live evidence per item).
3. `.claude/rules/timezone.md` §4 before Task 8's staleness test (no naive clock —
   `now_tashkent()` in tests).

## GOTCHAS
- Task 3 leaves the producer-tool tests red until Task 4 lands (service signature
  change) — run only Task 3's file, then do Task 4 immediately.
- `_card()` MagicMock factory in `test_mcp_producer_tools.py` must gain
  `card.phones = []` (MagicMock is not iterable) — Task 4 Step 1 does it.
- `test_normalizer_brain.py::test_producer_rules_carry_1d_contracts` pins the literal
  `record_identity_pending` in `8-producer.md` — flip the needle in the SAME commit as
  the brain edit (Task 5) or the suite goes red.
- `producer_outcome.py` arm removal flips an existing test's expectation
  (`test_producer_outcome.py`) — adjust it in Task 5, don't "fix" the service back.
- `_is_thread_gone` rename: only 2 internal call sites (`topic_service.py` 142/242);
  nothing else imports it (grepped).
- The AGE_STOP keyboard probe showed BOTH return/archive currently primary on a
  no-active-tracks card — Task 11's new pair (return=danger, archive=primary) is a real
  behaviour change, and `_archive_callback_buttons` must NOT be called for AGE_STOP
  anymore.
- 5 RED probes were run at Plan (see the plan's RED-FIXTURES gate line) — the
  behaviour-change fixtures are genuinely red today; don't skip the red run.
- `PassportRecord.created_at=None` (hand-built test rows) → treated as NOT stale
  (Clarify 2) — mirror `_passport_part`, don't invent a refusal.
- `deliver_message` general path (`send_id=None`, thread 1) has NO rebuild — a
  thread-gone there propagates (General can't be deleted).
- Suite scope: enums + fold are cross-cutting — Task 18 runs FULL `pytest tests/`,
  not the fast subset.

## NOT DONE / residual (mandatory)
- No code written this session — Plan only; every claim about future behaviour lives
  in the plan as tasks with named tests.
- Acceptance re-runs (Z1.2, Z1.4, Z1.5, F-Z8a, F-Z4a, Z4.5, Z9.6, Z8.2, Z7.1/Z7.2) are
  live-LAB checks owed at Post-work (`others/acceptance/README.md` entry point) — not
  automatable in the suite (testing.md #25: no real `claude` in tests).
- Manager-skill sync (Task 17) was NOT drafted at Plan — the exact popup strings to
  quote exist only after Tasks 11–13 ship; Task 17 locates the skill via the grep given
  there.
- process-observations: 1 row appended this session (Design session-end mechanics
  unenforced — the repaired catch-up is this phase's evidence).

## NEXT
Execute — invoke `dev-execute` → work the plan's 18 tasks → per-task commits + updated
hand-off.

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
