# Ledger — lab-dob-cross-check · PLAN (2026-08-05)

Session model Opus 5 (1M) — matches `agent-models.md` («Plan / Execute → Opus 5 + xhigh»);
checked against the table at session start and reported in the first message, no mismatch.
Session ran in worktree `lab-dob-design` on `worktree-lab-dob-design` — the main checkout is
claimed by a parallel live session, and the owner scoped the session there explicitly and said
not to merge. Subagents: ZERO (forbidden for the WORK of Plan — `process.md` Hard boundaries).

## Step ledger

- [x] Step 1 (Read everything, in full): DONE — design doc (485 lines) · the acceptance-queue
  file (246 lines, both pages) · `CLAUDE.md` + every auto-loaded `.claude/rules/*.md` ·
  SOURCE read in full or over the relevant span: `slot_matcher.py` (443) · `slotting.py` (293) ·
  `lab_intake_service.py` (1890, all three pages) · `lab_repo.py` (head, the query span, the
  tail) · `models/enums.py` · `models/snapshot.py` · `models/duplicate.py` ·
  `features/board/templates.py` · `features/board/intake_batch.py` (212) ·
  `features/dialog/runner.py` (497) · `features/dialog/handlers.py` (the two `state.clear()`
  sites) · `services/intake_queue_poller.py` (poll + repaint + retry spans) ·
  `libs/flows/observer_proposals.py` (seams, payloads, `build_reply_fate_hook`,
  `_classify_reply`) · `libs/flows/brain_dialog.py` (the turn body, the silent contract,
  `run_topic_turn`) · `libs/flows/topic_turns.py::TopicLine` · `libs/vision/prompt.py` (182) ·
  `libs/vision/prefetch.py` (230) · `libs/files/markers.py` ·
  `libs/llm/engine/document_reader.py` (`DocumentFacts`) · `ai/surfaces/lab-operator/CLAUDE.md`
  (213) · TESTS: `test_templates.py` (185) · `test_slot_matcher.py` (head + helpers) ·
  `tests/apps/lab/services/conftest.py` · the four `FileVerdict` enumeration sites ·
  `test_lab_operator_brain_drift.py` · `test_logging_events.py` · `test_rule_guards_drift.py`
  (container-get + drain spans) · `test_size_ratchets.py` ·
  `tests/libs/flows/test_observer_proposals.py` (the seam test) · DOCS:
  `docs/system/apps/lab/intake.md` §2 + the section outline · migrations `conduit/003`,
  `conduit/004`, `lab/001`.
  look-back: I re-checked what I had NOT opened and closed two real holes before writing —
  (1) `brain_dialog.py`'s silent-turn contract, which decides whether a `[[FACTS:]]`-carrying
  reply survives at all, and (2) `intake_batch.py`, which turned out to be the correct home
  for the disarmed re-run and saved inventing a second task set. What I did NOT read in full,
  stated rather than hidden: `docs/system/apps/lab/intake.md` (740 lines — I read §2 and the
  outline, the only part T14 edits) and `brain_dialog.py` lines 1–99 / 805–922 (imports and
  the DM confirm path, neither on this phase's road).
- [x] Step 2 (Skill checklist + audit trail): DONE — the audit table is in the plan's Context
  briefing, one line per skill with read/skip AND its reason. READ IN FULL: `python-idioms` ·
  `error-handling-patterns` · `structured-logging` · `python-testing-strategies` ·
  `postgres-patterns` · `async-python-patterns` · `test-quality` · the `dry` `SKILL.md` + ALL
  12 `cards-*.md` shards + `docs/system/dry-registry.md`. READ PARTIAL, stated as such:
  `python-design-patterns` lines 1–200 (Overview + Patterns 1–5; the phase adds one frozen
  value dataclass and no GoF pattern, so 6–11 are untouched). SKIPPED WITH PROOF:
  `redis-patterns` (no redis-py call added or changed — the stash rides aiogram's
  `FSMContext`) · `telegram-features` (no new `bot.<method>()`, handler, keyboard, FSM state
  or update type, so mock parity is untouched too) · `fastapi-patterns` (no `api/` route) ·
  `docker-patterns` / `docker-networking-images` (no deployment change) ·
  `python-performance` (two indexed point queries on a ≤30-files-per-girl-per-day path).
  `context7` NOT TRIGGERED, and recorded as such: no task names a library, SDK, external API
  or CLI.
  look-back: the honest miss is `python-design-patterns` — 200 of 469 lines, said in the table
  instead of claimed as a full read. Everything else was read whole or skipped with a
  checkable proof, not a hand-wave.
- [x] Step 3 (Best solution + codebase study + reuse): DONE — the External-API verification
  ledger is EMPTY BY CONSTRUCTION and recorded that way in the plan, not left blank: this
  phase adds and touches NO external dependency, so there is no constructor / call / errors /
  retry / limits surface to prove. Reuse gate: all 12 dry shards + the registry read in full;
  the reuse probe RE-RUN at Plan for the three concepts the design's probe did not cover
  (`uv run python -m tooling.dry.probe.reuse_probe "mixup answer fate hook seam, disarmed
  re-submit of stashed files, mime by file kind map, sibling ambiguity stash entry" --area
  apps/lab --area libs/flows` → «families in your area: 0») and pasted into the plan. SIX
  components reused through their carded extension points (`slot_matcher` · `slotting` ·
  `FateHookSeams`/`build_reply_fate_hook` · `intake_batch` ·
  `intake_queue_poller::MIME_BY_KIND` · `file_marker_line`); TWO near-neighbours named with
  the reason they are NOT reused (`bare_capture`, `topic_turns`); NEW COMPONENTS: none. Two
  internal facts proven by RUNNING rather than recalling: the ruff `max-args` boundary (probe:
  `self` + 8 params passes, `self` + 9 fails, so the cap is 8 EXCLUDING `self`) and the
  RED-fixture probe recorded under Step 6.
  look-back: the card I nearly skipped is the one that paid — `intake_batch`'s recorded
  «do NOT unify with `topic_turns`» verdict is what stopped me building a second
  fire-and-forget task set for the disarmed re-run.
- [x] Step 4 (Re-review the design — completeness): DONE — FIVE gaps found and closed, each in
  the plan's Clarify log with its proof. (C1) `DobMismatch`'s stated home («where `Escalation`
  is» = `slot_matcher.py`) is a CIRCULAR IMPORT, because `slot_matcher.py:29` already imports
  `SlottingInput` from `slotting.py` — moved to `slotting.py`. (C2/C3) «Plan wires the exact
  hook» was open — resolved to a new optional `FateHookSeams.mixup_answer`, dispatched before
  the fate-row write so an analytics fault cannot swallow a human's answer. (C5) nothing
  distinguished a sibling-belt stash entry from any other `DISPUTED_MATCH` one — resolved with
  an additive `PendingGlanceFile.sibling_names` that doubles as the source of
  `mixup_cleared_names`. (C12) the design clears the stash only on «mixed up» — BOTH branches
  must, or the once-per-pack check stays permanently true and a later `RELAY_OUT` carries the
  entries as files it answers. (T8) the deduplicated fork must still `mark_done` its queue
  row, or the poller re-runs the file and asks a SECOND question. The feature's spec
  (`intake.md` §2) and the brain were re-reviewed for missed outcomes and became the
  enumerated T14 / T13 sync tasks. The Plan stage asked the owner NOTHING (his standing rule);
  the two owner-facing items — the queue-№8 sequencing gate and the Execute model for brain
  wording — are SURFACED in the plan and the chat report instead of being decided here.
  look-back: I nearly wrote the plan straight from the design's §4.3 placement sentence.
  Opening the actual import line is what caught the cycle — the habit to keep is «open the
  file the design names; never trust the design's sentence about it».
- [x] Step 5 (Write the plan): DONE —
  `docs/development/plans/2026-08-05-lab-dob-cross-check-plan.md`: 15 TDD tasks with a
  dependency graph, per-task files / interfaces / steps / DoD / risk-rollback, a 16-row
  Clarify log, a 17-row blast-radius table, a 30-row spec-coverage map, an enumerated
  knowledge-sync task (T14 names WHICH harden-skill template syncs WHICH file), and the
  sequencing gate stated at the top. `superpowers:writing-plans` shape applied (bite-sized TDD
  steps, No-Placeholders) with this cycle's overrides: the cycle save path, no superpowers
  executor header, no end-of-plan question.
  look-back: the part that earns the plan's length is the blast-radius table — every row there
  is a red Execute run that will now not happen. The per-task prose is compressed to what a
  zero-context executor cannot re-derive.
- [x] Step 6 (Self-verify gate): DONE — all 16 gate items walked with fresh eyes; the
  `## Self-verify (gate — Plan)` block sits in the plan with every item PASS (none N/A, none
  left `- [ ]`) and all EIGHT named gates present. THREE real defects found in my own draft
  and FIXED before the block was finalized: (1) PATH-PIN was factually WRONG — I claimed
  `tests/apps/lab/features/board/test_intake_batch.py` did not exist; it does, and the line now
  names the two genuinely-new files instead; (2) the T8 dedup branch was missing its
  `mark_done`, which would have let the poller re-ask a question the worker had already
  answered; (3) the CROSS-REFS line overstated its own evidence (it claimed all 16 clarify ids
  are cited elsewhere — five are not, and it now says so precisely). RED-FIXTURES proved by a
  live probe (throwaway under gitignored `others/`, deleted after): the lab response schema
  declares exactly `['doc_type']` so T1's guard genuinely fails · `SlottingInput` has no
  `dob_mismatch` · `FileVerdict` has no `REJECTED_WRONG_DOB` · `templates` has no
  `BRAIN_WORDED_VERDICTS` · `LabRepository` has neither new method · `match_perception`'s live
  signature is the 3-positional one · and `_parse_form_date` really returns `None` for
  `"1989"` / `""` / `"12.11.1989"` and `date(1989, 11, 12)` for `"1989-11-12T00:00:00"`, which
  three T5 cases depend on. Also swept the plan for Cyrillic (STRICT ENGLISH): three hits
  fixed — a proposed production comment quoting the withdrawn Russian string, one Russian word
  in T13's prose, and a grep pattern rewritten to its Latin half.
  look-back: the gate caught a wrong factual claim I had written INTO the evidence block
  itself. What caught it was mechanical — `ls`-ing and grepping my own assertions rather than
  re-reading them. That is the one step I would refuse to shorten.
- [x] Step 7 (Test scope): DONE — `uv run pytest tests/` is the ONE canonical command
  (`testing.md` §1) and every task's DoD ends on it; narrower paths appear only as the inner
  edit-run loop. The mypy scope is `uv run mypy apps libs main.py` at ZERO, with the separate
  `tests/` ratchet ceiling of 27 named in T15.
  look-back: re-checked that no task quietly proposes an enumerated subdirectory subset as
  «the» command — none does.
- [x] Step 8 (Finish): DONE — the self-verify block is confirmed complete in the plan; this
  ledger is staged into the plan's own commit; the hand-off is updated to `NEXT: Execute` with
  the Plan work-commit hash, and the backlog row's Status is synced, committed separately per
  the hash rule. Selfheal observations journaled this session: **1** — `repair 524`, the lab
  poller's repaint posting its outcome reply unanchored (`repaint_from_trail` passes
  `source_message_id=None` into the outcome seam although `QueueRow.source_message_id` is
  persisted for exactly that purpose, contradicting queue §9's anchor rule). A bot-behaviour
  finding, so it lives in the selfheal DB and the chat report only — never in the backlog
  without the owner's word.
  look-back: what I deliberately did NOT do is merge this branch into master — the owner
  scoped the session to the worktree and said not to. That leaves the Design session's
  residual standing, and it is restated in the hand-off's NOT DONE rather than quietly carried.
