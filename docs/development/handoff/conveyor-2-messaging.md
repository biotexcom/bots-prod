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
- [x] Execute · commits `882207d2..d86395d0` (18 pathspec commits, one per task/amendment/audit; T1 `16ef377e` → T15 `3b62c9fb`, audit `d86395d0`)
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

## SCOPE of next step (Post-work)
All 16 plan tasks are implemented, committed and gated (final suite `7009 passed, 1 xfailed`,
exit 0 — the `d86395d0` gate; the 10-probe belt 10/10 PASS,
`others/acceptance/conveyor-2/observer/runs/2026-07-16/report.md`). Post-work owns: the
reviewer fan-out over the whole phase diff (`fc2c45e7..d86395d0`, ~7.4k insertions / 138
files), `/lint` → `/test-quality` → `/audit`, fixes, then the phase teardown (delete
plan+hand-off+backlog row, seed f8) per `dev-post-work`. Repo-wide pre-existing lint debt
(~24 E501/B008/RUF009/PLR0913 findings in `tests/apps/potential/` + `fold.py`, all present
at `fc2c45e7`) is Post-work `/lint` territory — this phase fixed only the ones adjacent to
its own edits.

## READ-FIRST
1. `git log --oneline fc2c45e7..d86395d0` — the 18 Execute commits ARE the change narrative
   (each message carries its task's what/why/evidence).
2. NEW spec `docs/system/apps/doctor/observer.md` — the shipped observer in one file
   (fate table, lifecycle, edge rulings); `verdict.md` for the press/commit chain.
3. The probe report `others/acceptance/conveyor-2/observer/runs/2026-07-16/report.md` +
   `others/acceptance/conveyor-2/observer/PLAYBOOK.md` — what the belt proved and what it
   deliberately does not cover.
4. The plan `2026-07-16-conveyor-2-messaging-plan.md` §Spec-coverage map — for the reviewer
   fan-out's per-task anchors.
5. `dev-post-work` (stage skill).

## GOTCHAS
- **PARALLEL-SESSION COMMIT SWEEP is live.** `dry-4-research-brief.md`,
  `process-observations.md`, `tooling/dry/probe/kpi.json` are dirty in the shared checkout.
  Pathspec EVERY commit + `git show --stat` after (all 18 Execute commits verified clean).
- **Owner directive tightened LIVE at T13 (2026-07-16): ZERO Cyrillic in the operator brain
  bundles** — including examples and fixed wordings (memory
  `feedback-brains-english-only-enums` updated; pin `test_operator_brains_are_pure_english`).
  OUT of that pin's scope by the same ruling: bilingual qa-assistant manager skills,
  `ai/common/rules/*` (5 RU lines in `dialog-output.md`), the normalizer RU/UZ glossary —
  the owner decides those separately (proposals block).
- The lab confirm's fate row classifies as `verdict` when the `[[FACTS:]]` json has no `kind`
  key (`_classify_reply`'s fallback) — deliberate; the lab surface tag distinguishes it.
- The fate hook fires only for POSTED replies — a `[[SILENT:]]` turn can never leave a row.
- `expire_pending_for_topic` IS wired into BOTH topic sweeps (`scheduled_jobs.py`) — do not
  re-add an expirer.
- Probe-belt harness traps (documented in the PLAYBOOK §Harness notes): corpus-girl vs
  fixture-girl mismatch reads as an honest silent; a scratch asyncpg pool needs
  `libs/providers/infra.py::_init_connection` (JSONB codec) or hook inserts die inside the
  hook's own catch; multi-turn probes need the bot's `RedisSessionStore` or turn-2 answers
  read as fragments.
- Edited/deleted human messages after the brain read them: ACCEPTED behaviour, documented in
  `observer.md` §Edge rulings (owner ruling 9, 2026-07-16).
- Reviewer worktrees must be removed before repo-wide rglob drift-locks run (bit f4).
- Voice lines enqueue when transcription finishes (may follow a later text line) — accepted,
  rare (~1% of doctor traffic); do not «fix» the ordering with blocking calls in the handler.

## NOT DONE / residual (mandatory)
- **LIVE acceptance on the real Telegram dev bot still OWED, owner-run** (as it already was
  for f5a/f6): the probe belt proves brain judgment + the real fate plumbing (SQL oracles on
  the scratch PG) with Telegram mocked; the aiogram press/keyboard glue is pytest-proven, not
  group-live-proven. The plan's «live subset on the LAB dev bot» was NOT run this session —
  deliberate: the bot is not running, the fixture doctor group is the owner's live-acceptance
  stand, and the belt's SQL oracles already satisfy the DoD's fate-row evidence.
- Voice transcription proven by unit tests + fixture (`tests/libs/vision/test_transcribe.py`),
  NOT against a real Telegram voice file (needs the live bot).
- Post-work's reviewer fan-out + `/lint`/`/test-quality`/`/audit` not run (they are Post-work
  by definition). Known pre-existing repo-wide lint debt: ~24 findings in
  `tests/apps/potential/` + `fold.py` RUF009, all present at `fc2c45e7` (verified by stash-diff).
- `probe_01`'s corpus chatter thread was swapped for fabricated neutral chatter (the corpus
  thread 699914 is genuinely relay-worthy — recorded as positive evidence, not hidden).
- The probe scratch DB `observer_probe_f7` persists on the test PG (:5433) as evidence — safe
  (tmpfs, auto-clears on container restart); drop manually if unwanted.
- **Per-turn LATENCY instrumentation added to the probe harness but NEVER exercised live**
  (owner stopped the verification run — model calls cost real usage). What was changed
  (all in the gitignored `others/acceptance/conveyor-2/observer/probes/probe_lib.py`):
  `ask()` and `ask_lab()` now wrap every model turn in `time.monotonic()` and append the
  duration to a module-level `_TURN_TIMES` list; `report()` drains that list into a
  `--- timing (message sent → model reply ready) ---` block — one `turn N: X.Xs` line per
  turn — printed AND persisted into each `runs/<date>/probe_*.md` artifact. The FIRST
  fresh-session `run_all.py` sweep will prove it; if the timing block is missing from the
  new artifacts, debug `probe_lib.py` (the wiring is 8 lines, grep `_TURN_TIMES`). The
  owner explicitly wants this number tracked on every future sweep: wall seconds from
  "prompt handed to the model" to "reply ready", per turn. Production adds the conductor's
  3 s quiet-window debounce (max 15 s) on top of it — state both numbers when reporting
  timings to the owner.
- process-observations appended this session: 0 (honest zero — the two process learnings are
  encoded in the PLAYBOOK §Harness notes + this hand-off, both phase artifacts, not
  rule/skill defects).

## NEXT
Post-work — invoke `dev-post-work` → reviewer fan-out over `fc2c45e7..d86395d0` +
`/lint` → `/test-quality` → `/audit` → fixes → phase teardown + f8 seed.

## OUT of scope
- f8 (bare-file triage §4.17-B + smart buttons §4.17-C + girl-less shelf §4.19; General threads
  stay deliver-only C26), f9 (program questions §4.14, §4.18-B3/B4+C, the repeat-entry CARD
  render — the EVENT ships in f7, design §4.6).
- Conveyor-3 treatment execution.
- The manager's potential-pipeline flows/cards UX.
- Deployment (owner big-bang). Do NOT merge to `main`.

## ⚠️ Owner — proposals (f7 Execute additions + carried from f6; owner decides)
- **Brain-tuning findings from the probe-belt review with the owner (2026-07-16, owner-agreed
  → f8, carry into the f8 seed; each is a `1-observer.md` text change under the T13 pins).
  Verification for the implementing session: re-run the belt —
  `cd others/acceptance/conveyor-2/observer/probes && ENV=test uv run python run_all.py` —
  expected 10/10 PASS; findings 1+2 CHANGE probe 2's expected behaviour (turn 1 must then
  raise `[[CONFIRM]]` with `kind=verdict / decision=cure_first` instead of "no confirm") —
  re-point its checks FIRST, per `others/acceptance/conveyor-2/observer/PLAYBOOK.md`
  §Fresh-session re-run; every report now records per-turn latency (message sent → reply
  ready):**
  1. *Propose-first on clear content*: a concrete executable option voiced by the duty doctor
     (WHAT to do and WHERE is clear) → raise the proposal directly; the confirm screen IS the
     question (one ◀ press is cheaper than a clarify round-trip). Clarify questions are
     reserved for unclear CONTENT ("redo what exactly?"). Evidence: probe 2 turn 1 asked a
     clarify on «передать УЗИ у другого доктора» — content was clear.
  2. *"Do X, decide after" = a cure_first verdict proposal, not a relay* (owner ruling): a
     doctor's "redo the ultrasound elsewhere, we decide on the result" maps onto
     `cure_first` with a one-step plan (named investigation, `closing=true`) — recording it
     as a verdict plugs the girl into the conveyor cycle (plan step on the manager card, 🧪
     launch, automatic return to the doctor), while a relay is an untracked letter. The
     premature-cut rule still holds for the conditional REJECT half — cure_first expresses
     it honestly. Code already supports it (policy B: no motivation needed, closing step
     present).
  3. *Follow-up relay after a decision*: keep one-press-one-action (no combined proposals),
     but after a confirmed verdict the brain may immediately raise the companion relay
     proposal when the doctor asked in words to tell the manager something beyond the
     verdict; different kinds pending side by side is already supported by the fate table.
- **Non-owner-fixed display wordings shipped this phase (approve or reword):**
  `ObserverTemplates.relay_preview_to_manager()` / `.relay_preview_to_lab()` (the proposal
  preview headers), `.relay_no_manager()` (the G7 failure note),
  `.recipient_lab_name()` («лаборатория»/«laboratoriya») and `.recipient_manager_name()`
  («менеджер»/«menejer») in the sent-stamp. Only the stamp line itself + the doctor2_rejected
  popup were owner-verbatim (Q4/Q5).
- **Cyrillic sweep beyond the operator bundles?** The T13 directive was applied to
  `doctor-operator` + `lab-operator` (pinned). Remaining Cyrillic homes: `ai/common/rules/`
  (5 lines in `dialog-output.md` — design said «shared fragments unchanged»), the normalizer
  glossary rules, the bilingual qa-assistant skills (bilingual BY your own earlier decision).
  Say the word and a follow-up sweeps them.
- **`propose_relay` attachment msg ids are not stored in the payload** (the repo interface is
  plan-pinned); the sent-stamp anchors on the proposal message only — fine today, listed for
  completeness.
- **`sender_name` additive payload key** on relay events (doctor's display name inside
  `doctor_message`/`lab_message`) — additive per database.md §20, flagged as an interface
  addition beyond the design's explicit key list.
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
