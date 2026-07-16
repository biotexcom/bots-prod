# Hand-off — conveyor-2-messaging (f7) — the silent observer

**Backlog row:** `docs/development/backlog.md` → conveyor-2 section → "f7 conveyor-2-messaging".
**Design:** `docs/development/plans/2026-07-16-conveyor-2-messaging-design.md` (READ FIRST — the
full phase spec; it absorbs the owner's 2026-07-16 observer protocol AND his five Design-stage
decisions, and records the parent-design AMENDMENT). Parent:
`docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` §4.23-A f7 row (deeper background
only — where the phase design and the parent disagree, the phase design + its AMENDMENT note win).
**Plan:** `docs/development/plans/2026-07-16-conveyor-2-messaging-plan.md` (the 16-task TDD
plan — the Execute session's script; its Context briefing lists everything to read first).

## Checklist
- [x] Design · commit `91ae2bbe`
- [x] Plan · commit `3221e600`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The doctor/lab group surfaces flip from bot-led dialog to **silent observer**: the team writes in
the girl's topic as in the real clinic group; the brain raises ONLY business proposals with the
standard [✅][✏️][◀] row (relays any-direction + decision recording), every raise persists its
fate in `observer_proposals`. Plus carried f6 bugs №1/№3 and the owner-mandated 10-probe
real-dialog test as the LAST Execute task. Design §3 = the approved 16-item change list.

## LOCKED decisions (owner — never re-litigate)
- The full observer protocol of 2026-07-16 — now encoded in the design (silent-by-default, two
  raise-triggers, one button set, sent-stamp, commit-what-is-on-screen, brain-composed toast,
  incoming relays buttonless + quoted, composition rules, file registry by number, all four
  directions, removal inventory, lab under the same comb, fate table, justification policy B).
- **Single-tier Sonnet 5 observer** (owner Q1, 2026-07-16): no Haiku classifier, no
  Fable-decides split; the fate table supplies the data to revisit tiers later BY NUMBERS.
- **Decision-rights matrix, per person (owner, re-confirmed 2026-07-16):** group 1 — chief
  doctor: verdict ✅ / repeat-entry ✅ / program-switch ✅; doctor: ✅/✅/✅; nurse: ❌/✅/❌.
  Group 2 — the doctor only for ALL three kinds. Brain layer (whose words count) + code layer
  (press gate + B1 cited author), one shared enum.
- **Evidence mirrors policy B** (owner Q3): `evidence_file_nos` mandatory ONLY on `rejected`;
  voiced-else-empty otherwise. Motivation likewise (policy B); `reason_code` stays required.
- **Template verbatims approved** (owner Q4/Q5) — design §4.15 registry: the sent-stamp line
  (appended at the BOTTOM of the proposal message by edit) and the `doctor2_rejected` popup.
- **NO nightly cleanup of abandoned drafts** (owner 2026-07-16) — do not build one.
- Big-bang: not on prod until fully ready; gaps that a later phase closes stay open by design
  (`feedback_conveyor_no_interim_stubs`). Never merge to `main`.
- Brain instruction text English-only; code↔brain vocabularies are imported ENGLISH enums;
  interface tokens byte-identical (drift-lock pins). `SYNTHETIC_CONFIRM_PRESS` dies WITH its pin
  in the same change (design §4.9).
- The f5a conductor is the substrate — the observer builds ON it (design fork A).
- The manager's potential-pipeline form-flows and cards UX stay untouched.
- Bug №2 (f6) is DISSOLVED by locked rule 5 — documented in the design AMENDMENT; do not build
  the old fix.

## SCOPE of next step (Execute)
Implement the plan's 16 tasks IN ORDER (Task 4 waits for 1+2+3; Task 9 before Task 10; the
10-probe suite is Task 16, LAST). Per task: failing test → RED run → minimal impl → GREEN →
full `pytest tests/` → pathspec commit. The plan is at the owner's 16-task cap — the f7/f7a
re-slice was NOT triggered. Task 4 Step 1 (the baseline snapshot on the OLD brains) MUST run
before ANY brain-file edit — Tasks 4 and 13 both check it. The plan's Clarify log (15
entries) is binding — it closes every mechanism the design delegated (per-item seen =
`seen_event_ids` additive key; `answers_ref` tokens; ToolContext additive field; the
`DoctorDispatcher.deliver_manager_message` seam; relays are NOT rights-gated on press).

## READ-FIRST
1. The PLAN `2026-07-16-conveyor-2-messaging-plan.md`, top to bottom — the Execute script
   (its Context briefing + Clarify log + per-task Interfaces are binding).
2. The phase design `2026-07-16-conveyor-2-messaging-design.md` — the spec behind every task
   (§N references in the plan point here).
3. `docs/system/libs/flows/topic-turns.md` + `docs/system/apps/doctor/verdict.md` — the
   substrate contracts being edited.
4. `others/acceptance/METHOD.md` + `others/harvest/data/analysis/REPORT.md` — for Task 4
   Step 1 (baseline snapshot) and Task 16 (the probe suite).
5. `dev-execute` (stage skill); `dev-ai-brain` before Task 13's brain phrasing; project
   memory `project-conveyor2-f7-observer-verbatims` for every display string.

## GOTCHAS
- **PARALLEL-SESSION COMMIT SWEEP is live.** `dry-4-research-brief.md`,
  `process-observations.md`, `tooling/dry/probe/kpi.json` are dirty in the shared checkout.
  Pathspec EVERY commit + `git show --stat` after (this session's `91ae2bbe` verified clean).
- The `dry` gate auto-stages regen artifacts INCLUDING `tooling/dry/probe/kpi.json` — unstage it
  before any phase commit.
- Corpus facts to trust (measured 2026-07-16): chief doctor 32 msgs / nurse 27 / gynecologist
  668; «chief interjects during confirm» = ZERO in 7 months — keep the race machinery at design
  §4.5's level, do not re-grow variant-A complexity.
- Live probes cost real model calls — probe subset live, bulk offline (f6 T13 precedent).
- Edited/deleted human messages after the brain read them: capture is append-only, the proposal
  reflects what was read, a human corrects with words — ACCEPTED behaviour, document in the spec
  (owner edge-case ruling 9, 2026-07-16).
- Reviewer worktrees must be removed before repo-wide rglob drift-locks run (bit f4).
- The engine keyboard variant defaults OFF (`observer=False`) — the DM-keyboard-unchanged
  drift-lock is plan Task 2 (design G5).
- Plan Task 4 is the phase's one MEGA-task (atomic by the §4.9 same-change rule); its
  RELAY_OUT branch lands as a logged no-op seam that Task 8 replaces — do not "fix" the seam
  early, and never leave it as `NotImplementedError`.
- Voice lines enqueue when transcription finishes (may follow a later text line) — accepted,
  rare (~1% of doctor traffic); do not «fix» the ordering with blocking calls in the handler.

## NOT DONE / residual (mandatory)
- No code changed this stage (Plan-only commit `3221e600`); the suite was not run (no code
  to verify — the Plan-time probes ran read-only python one-liners).
- The baseline (before) brain snapshot is NOT taken yet — it is Task 4 Step 1 at Execute
  (deliberately: it burns model calls and must run right before the edits it guards).
- Two executor-side greps deferred by design (expected results stated in the plan): the
  doctor tool-module registration import site (Task 6) and the lab dialog spec section
  (Task 15).
- The §4.10 per-item seen mechanics is now DECIDED (plan Clarify 1) — no longer open.
- process-observations appended this session: 0 (honest zero — nothing new noticed; the
  AskUserQuestion item was recorded by the Design session).
- LIVE ACCEPTANCE of the doctor verdict flow (f5 9-probe suite + probe_10/11/12) still OWED,
  owner-run — WAITS for this phase by owner decision (the composer UX it would test is
  superseded).
- The f6-era deferred reviewer items live in the proposals block below — the 5 code-simplifier
  refactors are absorbed into design §4.16 bug №1; the rest still await owner decisions.
- process-observations appended this session: 1 (AskUserQuestion swallows preceding assistant
  text — dev-design Clarify candidate).

## NEXT
Execute — invoke `dev-execute` → implement
`docs/development/plans/2026-07-16-conveyor-2-messaging-plan.md` task-by-task (16 tasks,
probe suite last).

## OUT of scope
- f8 (bare-file triage §4.17-B + smart buttons §4.17-C + girl-less shelf §4.19; General threads
  stay deliver-only C26), f9 (program questions §4.14, §4.18-B3/B4+C, the repeat-entry CARD
  render — the EVENT ships in f7, design §4.6).
- Conveyor-3 treatment execution.
- The manager's potential-pipeline flows/cards UX.
- Deployment (owner big-bang). Do NOT merge to `main`.

## ⚠️ Owner — proposals (carried from f6 Post-work; owner decides)
- **pr-test-analyzer coverage gaps that SURVIVE the redesign:** pure-donor / dual-program
  `flight_cause` arming defaults; `doctor_forward_stuck` / `no_primary_send` escalation paths;
  `expected_line_for_snapshot` real-snapshot extraction; `record_donor_answer` `case is None`
  refusals; `_rebuild_rounds` with a still-open latest round; `verdict_plan_hint` `text_uz or
  text_ru` UZ-fallback. (The dialog-runner/confirm gaps die with the composer; the 5
  code-simplifier refactors are folded into design §4.16 bug №1.)
- **comment-analyzer rot notes:** `case_repo.py::verdicts_committed` implicit `ORDER BY id`
  latest-wins — add a guard comment/test; `doctor_dispatch.py:1-11` docstring's pre-existing
  «T15» (f5a-era) now ambiguous — prefix it with its phase tag.
- **Pre-existing debt (NOT f7 blockers):** `action_blocked_popup` unregistered in
  logging-events; repo-wide ~41 E501/B008/F401 in older files.
- **applied-sync (f6, after-the-fact review):** `timezone.md` CALENDAR-strip row; `main.md`
  lifespan boot-helper rows proposal.
