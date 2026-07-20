# Hand-off — conveyor-2-questions (f9)

**Backlog row:** `docs/development/backlog.md` → conveyor-2 section → "f9 conveyor-2-questions".
**Design:** `docs/development/plans/2026-07-20-conveyor-2-questions-design.md` (READ FIRST —
the f9 spec; its §0 carries the five owner clarifications of 2026-07-20 as LOCKED). Parent:
`2026-07-09-conveyor-2-doctor-design.md` §4.23-A row ф9 — the parent survives until f9's
Post-work (f9 is its LAST phase); where the f9 design and the parent §4.14/§4.18 conflict,
the F9 DESIGN WINS (it folds the owner's 16-item protocol + the 2026-07-20 decisions).
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `e72bd032`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The manager can ask the doctor a question about a girl BEFORE any lab workup (repeat-entry
ask, pre-entry health ask, and any other doctor-bound question about a girl), the doctor
answers from his group, and rulings land as recorded decisions on the girl's card —
program questions (§4.14), assembled multi-party decisions + repeat entries (§4.18-B3/B4
+ C), and the manager-brain remainders (§4.15-6/8/9).

## f9 QUESTIONS PROTOCOL — owner decisions (POINTER)
The owner-decided f9 questions protocol (two-scenes standard, night review 2026-07-16/17)
lives VERBATIM in project memory: `memory/project_conveyor2_f9_questions.md`. Discussion
CLOSED (owner, chat 2026-07-20): «нет ничего нет» — the 16 items are complete; the five
open conflicts were resolved as Design questions and live in design §0 (LOCKED). The
design doc is now the working spec; the memory file stays the protocol verbatims archive.

## LOCKED decisions (inherited — never re-litigate)
- Parent design §4.23-A is the phase map; f9's dependency «ф8» = ф8в complete (it is —
  f8a/f8b/f8c all closed 2026-07-20, Execute `f61a5dce..6e680e0e` + post-work
  `0601aef2`/`f343931d`/`904d8ab1`).
- Big-bang: NEVER merge to `main` (`feedback_conveyor_no_interim_stubs`); NO interim stubs.
- Brain edits: English-only zero Cyrillic; `dev-ai-brain` BEFORE editing; interface tokens
  byte-identical (`test_brain_contract.py` / `test_lab_operator_brain_drift.py`).
- Single-tier Sonnet 5 observer (the f10 bake-off owns any change).
- Delete-at-press (owner 2026-07-18): screens deleted AT the press, failure pages the
  error topic + manual owner replay; `write_confirmed_fate` = the one fate writer.
- The girl MUST exist in потенциальные for any doctor-bound question (protocol item 2 —
  ONE path only; see the memory pointer).
- **Design-session decisions (owner 2026-07-20, design §0):** NO button question-card —
  every ruling rides the observer (words → proposal → duty-doctor ✅) · NO girl-less
  General ask (§4.18-C path dead; content rules re-homed) · the DUTY DOCTOR presses
  whoever voiced (B4 press half superseded; addressing survives) · first-stage card
  carries the passport photo WHEN one exists, text card otherwise · line shapes
  owner-FIXED: `🔵/🟢/🔴 🥼 {дата} вопрос врачу` + everything in the expandable
  (`Вопрос: … / Ответ: …`), same line in the LIST row, ruling joins the IDLE (💤)
  candidates · cancel-before-answer = glyph flip ❓→🚫 (NO text tails) · popups approved:
  «🔴 Врач отказал в программе сурмама — ДИФ закрыт» and «🔴 Врач отказал до анализов —
  девушку можно только в архив» · full-stop card keeps EXACTLY 3 buttons (✏️/🗑/◀),
  applied to the existing reject-stop too (AGE_STOP untouched) · the LAB surface is
  entirely out of f9.

## SCOPE of next step (Plan)
Invoke `dev-plan`: read the f9 design IN FULL (all 16 §3 rows + §4 details + §5 grill
mitigations — each mitigation must land in a task), study the touched code, write the
zero-context TDD plan (≤16 tasks — at the §4.23-A cap; exceed → owner re-slices) at
`docs/development/plans/2026-07-20-conveyor-2-questions-plan.md`. The f8-shelf substrate
f9 builds ON (all shipped): observer proposals + fates + designated presser (f8a) ·
deliveries map `delivered_refs` + typed payloads + evidence albums (f8b) · lab-General
observer + `libs/telegram/board_card.py` / `dm_files.py` (f8c).

## READ-FIRST (for Plan)
1. `docs/development/plans/2026-07-20-conveyor-2-questions-design.md` — the f9 spec, IN
   FULL (§0 locked decisions · §3 the 16 rows · §4 details incl. draft brain rules ·
   §5 grill mitigations).
2. `memory/project_conveyor2_f9_questions.md` — the protocol verbatims (item numbers the
   design cites).
3. The extension targets, in code: `libs/flows/observer_proposals.py` (`_classify_reply`,
   `_DECISION_HOOK_KINDS`, payload map) · `apps/doctor/mcp_tools_decision.py` +
   `services/decision_rights.py` · `apps/doctor/services/board_service.py`
   (`open_case_surface`/`_post_anchor`/`_rebuild_rounds`) + `models/snapshot.py`
   (`CaseHeader`) · `apps/doctor/services/dialog_service.py::_first_turn_prompt` (the
   round-less branch) · `apps/potential/mcp_producer_tools.py` (`_program_gate`,
   `deliver_to_doctor` as the template for `ask_doctor`) ·
   `apps/potential/services/program_age_block.py` (`GateCause`, `compute_conduit_gates`)
   · `apps/potential/features/potential_pipeline/render/{track_line,idle_line,main_card}.py`.
4. `docs/system/apps/doctor/observer.md` — the shipped observer behaviour the new kind
   extends (synced at f8c).

## GOTCHAS (f9 Design session + carried from the f8 phases)
- **Plan asks the owner NOTHING** (standing owner rule) — every decision is already in the
  design; a gap found at Plan goes back through a Design amendment, not a chat question.
- **`_classify_reply` falls back to VERDICT on an unknown FACTS kind** — the
  `ObserverProposalKind.PRE_ENTRY` enum member MUST ship in the SAME task/commit as any
  brain rule naming the kind, plus the FACTS-vocabulary drift-lock (design §5.1) — else a
  pre-entry deny commits a REAL reject and full-stops the card.
- **Round-less (question-born) cases:** `_first_turn_prompt` calls
  `collected_set(latest.send_id if latest else 0)` — the no-rounds branch (design §4.4) is
  load-bearing, task it with a rounds-empty snapshot test; same for `_rebuild_rounds`
  (empty rounds → re-post the first-stage card) and `expected_line_for`.
- **`open_case_surface` must re-title at dispatch** — a question-born topic carries
  ❓/🟢/🔴/🚫 and today NOTHING re-titles at dispatch (the topic was always born there).
- **ONE fold rule:** every pre-entry consequence consumer (buttons, popups,
  `_program_gate`, brain STATE line, full stop) reads `compute_question_state` — never a
  second derivation (design §5.3).
- **`CaseHeader.passport_file_id` goes `str | None`** — read-both on persisted snapshots;
  `_post_anchor` gains the text-card arm.
- **Coverage twins for this phase:** scene1↔scene2 · allow↔deny · cancel↔answered ·
  question-born-then-dispatched — pair them inside the SAME tasks.
- **Reviewer-worktree CWD trap:** pin every git/pytest command to the worktree path in
  mutating agents' prompts; commit your own work BEFORE dispatch.
- **PARALLEL-SESSION COMMIT SWEEP:** stage with explicit pathspecs; stage and commit in
  SEPARATE Bash calls; never `git add` a directory.
- **The belt is gitignored** (`others/acceptance/conveyor-2/observer/` — PLAYBOOK.md holds
  probe oracles; fresh epoch-tid per run; scratch DB `observer_probe_f7` on :5433). Any
  observer boundary-signature change MUST grep+fix the belt in the same phase (f8b left 4
  probes silently broken; process-observations row filed).
- **Relay-reliability (OPEN, routed to f10):** the observer brain does not reliably turn
  an imperative "send this to …" into a `propose_relay` CALL (probes 06/15/16a red;
  probe_16b passes). Do NOT iterate wording — owner live acceptance + f10 nightly polygon
  own it.
- **Shared fate write:** `write_confirmed_fate` is the ONE CONFIRMED/EDITED_CONFIRMED
  writer — never a copy.
- **FSM stash at dialog entry:** `_enter_dialog` re-seeds the topic FSM but MUST carry
  `pending_files` over (post-work bug `904d8ab1` — a pre-dialog glance stash was wiped).
  Any new pre-dialog FSM key needs the same carry-over treatment.
- **delivered_refs / observer_proposals thread queries:** two WHERE variants
  (`IS NULL` vs `= $n`) — `IS NOT DISTINCT FROM` cannot probe the index (EXPLAIN-proven).
- **mypy per-file scope trap:** run the full changed-set check before claiming clean
  (f8c post-work found 7 strict errors Execute's per-task scope missed).
- **Coverage-twin discipline:** sibling pairs (confirm↔cancel, girl-topic↔General,
  doctor↔lab guard) get both tests in the SAME task.

## NOT DONE / residual (mandatory)
- **This session wrote the DESIGN only — zero production code, zero tests** (Design stage
  by definition; evidence: commit `e72bd032` touches only `docs/development/**` +
  `tooling/dry/probe/kpi.json`).
- **UZ halves of the two new popups are my standard mirrors** of the owner-approved RU
  (the prior-phase practice); not separately owner-reviewed — falls under the carried
  owner live acceptance.
- **The NEW jscpd clone in `apps/lab/services/intake_queue_poller.py` (166–187 ≈ 214–237,
  `_finish_repaint`/`_finish_retry` tails) is NOT fixed** — owner 2026-07-20: record only
  («просто записать в дизайн»); see the Owner-proposals row below. The dry gate counts it
  as `1 new` until fixed or baselined.
- process-observations appended by this Design session: **0** (honest zero — the one
  process-adjacent find, the dev-design×pre-mortem I/O conflict, was already logged by the
  dry-3 session).

## Residuals carried from f8c close (unchanged, mandatory)
- **LIVE acceptance of f7+f8a+f8b+f8c on the real Telegram dev bot still OWED, owner-run**
  — restart the dev bot AFTER any merge (METHOD trap 1); includes judging relay-reliability
  on fresh phrasings. (`ObserverTemplates.relay_no_recipient()` RU/UZ wording is owner-
  CONFIRMED 2026-07-20 — no longer a live-acceptance item.)
- **Voice transcription never exercised against a real Telegram voice file** — carried.
- **Relay path (belt probes 06/15/16a) still red** — routed to f10, deliberately not
  iterated.
- **The 6 corpus-anchored probes (f8c T15 Step 1) NOT written** (incl. the Dusbaeva
  Dilshoda 3-turn anchor) — need real corpus + owner live acceptance; owner/f10 own them.
- **Belt probe_14 supersede-strip red** — pre-existing f8b structural debt
  (`pending_proposal_id` FSM key gone), not an f8c regression.
- process-observations appended by the f8c Post-work session: **0** (honest zero — the
  session's findings were fixed in-session or recorded below; the Execute session's 1 row
  on the stale-belt gap already stands).

## ⚠️ Owner — proposals (updated after the owner-directed 2026-07-20 fix pass; owner decides)
Owner authorized "fix groups A, B and C" (chat 2026-07-20) — the following WERE applied
(commits on master, post `5b0bc2fe`): typed `PendingGlanceFile` stash entries with
`dump()`/`parse()` · exhaustive `match`+`assert_never` recipient dispatch (both sites) ·
`CaptureResult` NamedTuple on `capture_and_classify` · retry×glance-fork coverage test ·
`WorkingDay` NamedTuple · retro-report citation annotated · lab conftest factory under the
8-arg cap (defaults-dict) · the 37 strict-mypy errors in the three f8a-era test files ·
dev-post-work §6 worktree-guard-verdict rule (owner-authorized skill edit, GREEN-probed;
marker in `others/harden/`).

NEW from the f9 Design session (2026-07-20):
- jscpd NEW clone `apps/lab/services/intake_queue_poller.py:166-187 ≈ 214-237` — the
  done/dead-letter/bump tails of `_finish_repaint` vs `_finish_retry` (born in the
  owner-directed fix pass, post `5b0bc2fe`). Owner: recorded, not fixed in f9. Options
  when authorized: extract one `_close_retry(row, ok, notice)` tail (in-file, rule of
  two) or baseline it.

STILL OPEN (deliberately, with reasons):
- (a) `DeliveredRef.ref` typed per-kind models — condition-gated (the origin read side is
  typed via `RelayOrigin.parse`; the full split waits for a natural consumer).
- `GateCause` / `ProposalPressSide` splits — condition-gated ("when a 3rd consumer appears").
- f8a cosmetic function splits (`_validate_relay` / `_run_propose_relay` / `toggle_list`) —
  NOT done in the fix pass despite being named in its scope: untouched-since-f8a tested
  code; pure-churn risk judged higher than the cosmetic gain. Re-raise if still wanted.
- Two more pre-existing over-cap test factories (same debt class as the fixed lab one):
  `tests/apps/call_bot/features/trainee/test_templates_hypothesis.py:70` (9>8) and
  `tests/apps/call_bot/models/test_contact_hypothesis.py:26` (11>8).
- `GENERAL_THREAD_ID==1` defensive branch untested (acknowledged dead code by its comment).
- pr-test-analyzer f7 coverage gaps · `action_blocked_popup` unregistered · repo-wide ~41
  E501/B008/F401 · applied-sync rows (f6 `timezone.md` CALENDAR-strip + `main.md` lifespan;
  f8a `timezone.md` watchman row) — carried unchanged.
- Pre-existing `observer_proposals` topic queries use `IS NOT DISTINCT FROM` — accepted at
  f7 db-audit; same two-variant treatment as `delivered_refs` if it ever shows in EXPLAIN.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-20-conveyor-2-questions-plan.md`
(≤16 tasks; date = the Plan session's own date if it differs).

## OUT of scope
- f10 brain-polish (owns relay-reliability + the nightly polygon + the model bake-off).
- Conveyor-3 treatment execution; the manager's potential-pipeline flows/cards UX.
- Deployment (owner big-bang). Do NOT merge to `main`.
