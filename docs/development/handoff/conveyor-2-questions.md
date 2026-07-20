# Hand-off — conveyor-2-questions (f9)

**Backlog row:** `docs/development/backlog.md` → conveyor-2 section → "f9 conveyor-2-questions".
**Design:** `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` (READ FIRST —
the parent nine-phase map; the f9 slice = §4.23-A row ф9: program questions §4.14 ·
assembled decisions / repeat-entry §4.18-B3/B4 + C · manager-brain remainders §4.15-6/8/9.
This design survives until f9's Post-work — f9 is its LAST phase).
**Plan:** — not written yet.

## Checklist
- [ ] Design · commit `<hash>`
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
lives VERBATIM in project memory: `memory/project_conveyor2_f9_questions.md` — the single
source of truth; discussion is ONGOING (the owner will add items). The Design session
MUST read it in full and fold the settled decisions into the f9 design; open items go to
the owner as Design questions.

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

## SCOPE of next step (Design)
Invoke `dev-design`: frame the f9 slice from the parent design §4.14 / §4.18-B3/B4+C /
§4.15-6/8/9 + the owner's questions protocol (memory pointer above), pressure-test, write
the f9 design doc. The f8-shelf substrate f9 builds ON (all shipped): observer proposals
+ fates + designated presser (f8a) · deliveries map `delivered_refs` + typed payloads +
evidence albums (f8b) · lab-General observer with R4 `RelayOrigin` back-routing + silent
intake + `libs/telegram/board_card.py` / `dm_files.py` / `bare_capture.py` (f8c).

## READ-FIRST (for Design)
1. `memory/project_conveyor2_f9_questions.md` — the owner's protocol verbatims (ONGOING).
2. Parent design `2026-07-09-conveyor-2-doctor-design.md` §4.14 · §4.18-B3/B4+C ·
   §4.15-6/8/9 + the §4.23-A row ф9.
3. `libs/flows/observer_proposals.py` + `libs/flows/delivered_refs.py` — the f8 substrate
   f9's question/decision flows ride on (typed payloads, `RelayOrigin.parse`,
   `latest_with_origin`).
4. `docs/system/apps/doctor/observer.md` + `docs/system/apps/lab/general-board.md` —
   the shipped-behaviour specs (synced to code at f8c T16 + post-work re-verify).

## GOTCHAS (carried from the f8 phases)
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

## NOT DONE / residual (carried from f8c close; mandatory)
- **LIVE acceptance of f7+f8a+f8b+f8c on the real Telegram dev bot still OWED, owner-run**
  — restart the dev bot AFTER any merge (METHOD trap 1); includes judging relay-reliability
  on fresh phrasings and confirming `ObserverTemplates.relay_no_recipient()` RU/UZ wording
  (recorded in `memory/project_conveyor2_f7_observer_verbatims.md`, NOT owner-fixed).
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
- `ObserverTemplates.relay_no_recipient()` RU/UZ wording — owner confirms at live acceptance.
- Pre-existing `observer_proposals` topic queries use `IS NOT DISTINCT FROM` — accepted at
  f7 db-audit; same two-variant treatment as `delivered_refs` if it ever shows in EXPLAIN.

## NEXT
Design — invoke `dev-design` → `docs/development/plans/<date>-conveyor-2-questions-design.md`.

## OUT of scope
- f10 brain-polish (owns relay-reliability + the nightly polygon + the model bake-off).
- Conveyor-3 treatment execution; the manager's potential-pipeline flows/cards UX.
- Deployment (owner big-bang). Do NOT merge to `main`.
