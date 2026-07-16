# Hand-off — conveyor-2-messaging (ф7) — OWNER REDESIGN: the observer model

**LANGUAGE GUARD (owner directive 2026-07-16):** this protocol is deliberately RUSSIAN-FREE so
that no Russian word can leak from the spec into a code enum or a brain instruction (house rule:
code↔brain vocabularies are ENGLISH enums; RU/UZ display strings live ONLY in `_t()` templates).
Display strings are referenced here by their template SYMBOL, never quoted; corpus quotes are
referenced by message ID. Design and Execute keep this discipline: never copy a display string
into an enum, a payload key, or a brain rule.

**Backlog row:** `docs/development/backlog.md` → conveyor-2 section → "ф7 conveyor-2-messaging".
**Design:** parent `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` §4.23-A row ф7
(map line ~2086) + §4.17-A / §4.9 / §4.11 / §4.15-7 / §4.13 — the deeper spec, **BUT read the
«Observer model» section below FIRST: on 2026-07-16 the owner re-designed the interaction model
of the doctor/lab group surfaces in a long working session. The decisions below are OWNER-LOCKED;
the ф7 phase design must be built on them and must record a design AMENDMENT to the parent
(§4.13 dialog-composer flow and parts of §4.17-A are superseded).** NO phase design yet — Design
is this phase's first stage and writes it.
**Plan:** — not written yet.

## Checklist
- [ ] Design · commit `<hash>`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## NEXT: Design
Invoke `dev-design`. Inputs, in order: (1) this file top-to-bottom, (2) the parent §4.23-A ф7 row
+ §4.17-A/§4.9/§4.11/§4.13, (3) the shipped ф5/ф5а/ф6 behaviour specs (`docs/system/apps/doctor/
verdict.md`, `docs/system/libs/flows/topic-turns.md`, `docs/system/apps/potential/track-b.md`).
The design = the observer model below, refined into a full phase design (grill + edge cases +
task map), carving what dies / what is built / what is reused.

## WHAT this phase is
The doctor/lab group surfaces flip from «bot-led dialog» to **silent observer**: the team writes
in the girl's topic exactly as they always did in the real clinic group; the brain never replies
per-message, posts no prompts/stubs, and raises ONLY with a business proposal carrying the
standard three buttons. Messaging between parties (the original ф7 core — doctor↔manager↔lab
relays + inbox) is delivered THROUGH that same proposal mechanism. Plus two carried ф6 bugs
(№1 duty-scoped plan stamp, №3 pure-donor reject popup). Owner est.: old ф7 scope ~14–16 tasks;
the redesign REMOVES more than it adds, but if Plan exceeds the ≤16 cap → owner re-slices
(ф7а/ф7б, like ф5/ф5а).

## The observer model — owner decisions 2026-07-16 (LOCKED, never re-litigate)
1. **Silent observer.** The brain reads every batch in the girl's topic (the ф5а conductor stays
   as the listening substrate: FIFO + debounce + one turn per topic) but stays SILENT unless a
   raise-trigger fires. No per-message replies, no prompt/stub messages, no bot-led dialog turns.
   Everything is captured (ф2 DialogRecorder — already built, keeps working).
2. **Two raise-triggers, one shape — a PROPOSAL message:**
   - **Relay (any direction):** something in the conversation should reach another party —
     a question/request/info/files for the manager, the lab, or the doctor. The proposal shows
     the EXACT outgoing text + the resolved files.
   - **Decision:** a FINAL decision was voiced in the conversation — a verdict (code enum:
     `approved` · `cure_first` = approved-with-treatment · `rejected`), a repeat-entry decision
     (may she re-enter the program: yes/no/when), or a program switch. The proposal shows the
     classified decision + the composed conclusion text.
3. **Buttons — one set system-wide** (reuse `libs/flows/brain_dialog.py::_confirm_keyboard` +
   `libs/templates/flows.py` labels `confirm_label` / `edit_label` / `flow_cancel_label`):
   confident proposal → **[confirm] [edit] [cancel]**; unsure / a question from the brain →
   **[edit] [cancel] only — NO confirm button** (a low-confidence guess must be physically
   unconfirmable; the human answers in words).
4. **On confirm:** execute (send / record), strip the buttons, and append a SENT-STAMP to the
   proposal text (a short «sent to <recipient name>» display line — RU/UZ wording via `_t()`,
   owner approves the verbatim at Design); the proposal message STAYS in the topic as the
   team-visible trace (nobody asks the same thing twice). Decision → record to DB, PIN the
   conclusion in the topic, and the manager-side card redraws exactly as today (renders/gates/
   plans are verdict-driven, not button-driven — untouched).
5. **Confirm always commits what is on screen** (the owner's resolution of ф6 bug №2, now a
   model rule): a message landing in the same second does NOT block or void the press; the brain
   reads it on the NEXT observation turn and, if it materially affects a recorded conclusion,
   raises an AMENDED proposal; the new record supersedes (latest-per-round already built). When
   the late word comes from the chief doctor but the conclusion belongs to the doctor — the
   merged text goes to the DOCTOR for the confirming press (the conclusion is hers).
6. **Toast text is pre-composed by the brain** (the `[[TOAST:]]` interface token — shipped
   mechanism, owner 2026-07-04; code fallback when the brain skips it). Keep as is.
7. **Incoming relays need no buttons** — the brain just delivers. A reply to an earlier outgoing
   question is posted as a Telegram REPLY (quote) to that very proposal message
   (`reply_parameters` — shipped in ф6 T9), labeled with the answerer's name + attached files.
   A party-initiated question (nothing to quote) is a standalone message labeled with the
   sender's name and role (display template, `_t()`).
8. **Message composition for relays:** text + 1 file = ONE message (file with caption);
   text + N files = one album (media group) with the caption; caption > 1024 chars → text message
   + the album immediately after. The proposal in the topic previews exactly what will be sent.
9. **File references resolve by the case file registry:** every case file already carries a
   unique ordinal (`DoctorCaseSnapshot.file_no`, uniqueness enforced — `apps/doctor/models/
   snapshot.py`) and a Telegram `file_id` in the DB (lab intake tables) → the bot re-sends by
   file_id, no downloads. The doctor may reference a file WITHOUT a Telegram reply (by number or
   by description) — the brain resolves it to a `file_no` and the proposal SHOWS the resolved
   file (number + attachment), so edit/cancel catch a wrong guess. The parent's planned
   `read_case_file` + `file_no` tools (§4.13) serve exactly this — build them here.
10. **All directions:** doctor → manager, doctor → lab, manager → doctor, lab → doctor — one
    mechanism. Only OUTGOING is confirmed; incoming is delivered. The manager's side stays his
    existing bot chat/card surfaces (his normalizer form-flows are NOT touched by this redesign).
11. **REMOVED from the doctor surface:** the verdict-kind buttons on the board card; the bot-led
    dialog turns + all prompt/stub messages; the edit-hint toast (the whole dialog-composer
    screen dies with the model — the earlier standalone question about removing that toast is
    DISSOLVED, do not re-ask); the ф6 T15 stale-confirm machinery (pre-check +
    `SYNTHETIC_CONFIRM_PRESS` re-queue + drop-guard) — superseded by rule 5. Design lists the
    exact dead code to sweep. **Named toast inventory to remove on BOTH surfaces** (owner
    re-check 2026-07-16): doctor `edit_hint` (`apps/doctor/features/dialog/templates.py:17`,
    call site `handlers.py:167`) + doctor `confirm_stale` (same templates file); lab `edit_hint`
    (`apps/lab/features/dialog/templates.py:14`, TWO call sites `handlers.py:162` + `:225`) +
    lab `confirm_stale`. What SURVIVES: the brain-composed `[[TOAST:]]` on confirm (rule 6), the
    rights-refusal toast (matrix), the manager-card gate popups (ф6 — manager surface,
    untouched).
12. **Lab under the same comb:** silent slotting stays (already near-observer: files → vision →
    checklist card). The brain raises with the SAME buttons when unsure (e.g. an unrecognized
    file → a question with [edit][cancel], no confirm) or when relaying/confirming an outgoing
    text (today's lab dialog confirm = `_commit_lab_verdict`, `apps/lab/features/dialog/
    handlers.py` — Design re-shapes it into the proposal template). The lab board's OPERATIONAL
    buttons (`LabCardAction.ARRIVE` / `NO_SHOW` / `LIST_SHOW`/`LIST_HIDE` / `TOPIC` —
    `apps/lab/features/board/callbacks.py`; display labels in `board/templates.py`) are about
    visit facts, NOT dialog — they STAY. Lab surface language = UZ (existing `_t()` i18n; icons
    identical).
13. **NO nightly cleanup of abandoned drafts** — owner explicitly rejected (2026-07-16); with no
    bot-led dialogs there are almost no bot drafts to abandon anyway.
14. **Speed matters** (owner: the observer should analyze fast). Design may propose a two-tier
    turn (cheap fast model for the «raise or stay silent?» classification, Opus only to compose
    proposals) — this changes the locked «all surfaces on Opus» (§2.7), so it needs an explicit
    owner sign-off at Design; do not assume it.
15. **Every raise persists its FATE** (owner 2026-07-16): each proposal is one row in the new
    `observer_proposals` table with its full life recorded — what rose, from which messages, what
    was proposed, and how it ended (confirmed / corrected / cancelled / superseded / expired) —
    for analytics AND the brain-improvement loop. Full spec in «The fate table» section below.
16. **Justification («why») policy — owner FINAL, variant B (2026-07-16).** Whether the brain
    asks the doctor for the medical reason, per decision level and verdict kind:

    | Decision | Ask for the reason? | Notes |
    |---|---|---|
    | Verdict `rejected` | **YES — mandatory, as today** | The reason feeds the manager card's red reason line, the girl's explanation, and the doctor-2 supplement on a donor-try switch. The brain asks ONCE if not voiced (a clarify raise, no confirm button), then proposes. |
    | Verdict `cure_first` | **NO — never demanded** | The PLAN stays mandatory (cure-first-must-close rule, unchanged) — the plan IS the substance. A voiced reason is captured as text; empty is valid. |
    | Verdict `approved` | **NO** | A terse approval records as is (corpus-faithful). Voiced reason captured; empty valid. |
    | Repeat-entry (yes/no/when) | **NO — never** | A bare timing decision records as is. No justification field demanded. |
    | Program switch | **YES — mandatory** | The brain asks why the switch is possible / not possible, if not voiced; the reason lands in the PROGRAM_SWITCHED payload (additive JSONB key — safe per database.md §20; today that payload has no motivation at all). NO double-asking: the doctor-driven donor-try switch follows a `rejected` verdict whose reason is already mandatory — ONE voiced reason satisfies both (Design pins the mechanics). |

    Code implications (the invariant becomes KIND-DEPENDENT, not deleted): (a) tool invariant
    `apps/doctor/mcp_tools.py:263-266` (empty motivation → refuse) applies ONLY to
    `kind=rejected`; `approved`/`cure_first` accept empty motivation; (b) type lock
    `libs/doctor_link/__init__.py::DoctorVerdictRecord.__post_init__` (~line 118) — same
    kind-dependence; (c) brain rules `ai/surfaces/doctor-operator/.claude/rules/1-verdict.md`
    (gather-list ~17–95) + `ai/surfaces/doctor-operator/CLAUDE.md:36` rewritten to the table
    above; (d) consumers tolerate empty motivation on `approved`/`cure_first`: the fold's reason
    line (`compute_doctor_1st/2nd`), advisor HISTORY, card renders — no reason line when empty;
    the donor-try supplement (`_build_supplement`) is fed by the `rejected` verdict, whose
    motivation stays mandatory — so it keeps its content. ⚠️ ONE open sub-question for Design
    (owner writes the design himself — rule there): the SAME locks also require cited evidence
    (`evidence_file_nos` — a verdict must cite the analyses it rests on) uniformly;
    recommendation — MIRROR this table (mandatory on `rejected`, optional otherwise), but that
    is a proposal, not a decision.

## Decision-rights matrix (owner 2026-07-16 — both a BRAIN rule and a CODE lock on confirm)
| Decision | Group 1 (gynecologist + chief doctor + nurse) | Group 2 (second doctor) |
|---|---|---|
| verdict (`approved`/`cure_first`/`rejected`) | doctor, chief doctor | doctor only |
| repeat-entry (yes/no/when) | doctor, chief doctor, nurse — any | — |
| program switch | **NOT RULED — Design asks the owner** (default proposal: same as the verdict row of that group) | same |

- Brain side: whose words COUNT as a decision (the nurse voicing an approval is NOT a verdict;
  her post-delivery waiting-period ruling IS a repeat-entry decision — corpus-confirmed).
- Code side: the confirm press-gate extends the shipped D5 rights check (`verdict_rights.py`) to
  a matrix (decision kind × role × group). Wrong role presses → self-dismissing toast, press
  ignored (existing middleware.md §5 pattern). Roles come from the speakers registry
  (`apps/doctor/services/speakers.py::SpeakerRole` — doctor/chief_doctor/nurse/manager/owner —
  already an English enum).

## The fate table (`observer_proposals`) — owner 2026-07-16
Storage: the ONE production PostgreSQL (schema `call_bot`), a NEW table — NOT rows in
`candidate_events` (that is the girl's business history; folds iterate it — ops/analytics data
follows the `llm_usage` precedent). Migration folder: `db/migrations/doctor/` recommended
(the conduit's home) — Design finalizes. One row = one RAISE:
- **who/where:** `contact_id` FK · `surface` (`doctor_1st`|`doctor_2nd`|`lab`) · chat_id+thread_id.
- **what:** `kind` (`relay_out`|`verdict`|`repeat_entry`|`program_switch`|`clarify`) ·
  `confidence` (`confident`|`unsure` — drove the confirm-button presence) · `summary` text
  (human-readable one-liner composed AT propose time — HITL best practice: approvers never parse
  JSON) · `payload` jsonb (outgoing text, file_nos, recipient, classified decision) ·
  `proposal_msg_id`.
- **from what:** `trigger_span` jsonb — the observed message-id window it rose from (enables
  exact replay through `brain_fixture`).
- **versioning:** `brain_version` (git sha of the brain rules) + `model` — without these,
  before/after comparison of brain edits is impossible (the Langfuse dataset-regression idea).
- **FATE:** `fate` (`confirmed` | `edited_confirmed` (+`edit_diff` jsonb before/after) |
  `cancelled` | `superseded` (+self-FK `superseded_by`) | `expired`; NULL = pending) · `fate_at` ·
  fate actor (id+role) · `wrong_role_presses` counter. Vocabulary mirrors the industry HITL set
  (approve/edit/reject/respond — LangChain HITL, HumanLayer).
- **effect:** `effect_event_id` (the produced `candidate_events` row for decisions) OR `relay`
  jsonb (sent msg ids, recipient, `sent_at`, `answered_at`, answer msg id).
- **Indexes:** (contact_id, created_at DESC) · (fate) · (kind, fate) · (brain_version).
Free derivatives (queries, not new machinery): **inbox** = relays with `answered_at IS NULL`;
**brain scorecard** = fate counts per brain_version; **misses** = decisions in candidate_events
with no matching proposal (silent turns are already in the ф2 capture); **three latencies** =
trigger→proposal (brain speed), proposal→fate (team speed), sent→answered (manager speed).
Improvement loop (in-house Langfuse-style): pull `cancelled`/`expired` + misses → tune rules →
replay the same `trigger_span`s via `brain_fixture` → compare fates before/after → ship.
The real-dialog test (below) asserts every probe's fate row lands correctly.

## Carried ф6 bugs — in scope
1. **Bug №1 [HIGH] — duty-scoped plan-step stamp.** `PlanStep` drops `verdict_event_id` (the fold's
   `_Working` carries it — `apps/potential/services/track_state/verdict_plan.py`); both stamp
   sites re-derive it as the GLOBAL max DOCTOR_VERDICT id: `verdict_treatment_flow.py:114`
   (treatment entry) and `mcp_producer_tools.py::_resolve_plan_stamp` (lab-send stamp). A
   dual-program girl (surrogate_donor) with a doctor-1 `cure_first` step under a later doctor-2
   verdict gets the wrong stamp → the step never marks started/done (pending forever) or
   mis-marks doctor-2's same-order step. Fix: put `verdict_event_id` on `PlanStep`; the
   treatment entry uses `step.verdict_event_id`; for the lab-send stamp the advisor STATE plan
   line numbers steps CONTINUOUSLY across both doctors (same deterministic order as
   `compute_verdict_plan`) so the brain-passed number is unambiguous; code maps number →
   (verdict_event_id, order). Re-point `test_conveyor_treatment.py:157-181` (currently locks the
   global-max behaviour). Bundle the 5 reverted code-simplifier refactors (same files; listed in
   proposals below).
2. **Bug №3 [LOW] — honest popup for a rejected pure donor.** `program_age_block.py::_donor_flight`
   has no `d2_stage == "rejected"` branch → falls through to the `doctor2_pending` cause, so the
   popup (`popup_flight_doctor2_pending()` — a "will open after doctor 2 concludes" text) lies
   once doctor 2 already rejected. Add a `doctor2_rejected` GateCause + a new bilingual popup;
   `full_stop` semantics unchanged. VERBATIM popup wording (RU/UZ) = the owner provides at
   Design (a short candidate was agreed in the 2026-07-16 chat). Re-point
   `test_conduit_gates.py::test_pure_donor_d2_reject_not_full_stop` + the UZ-branch test.
3. **Bug №2 — DISSOLVED by the model** (rule 5 above). Document in the design; do not build the
   old fix.

## Edge cases Design MUST resolve (each gets a design decision, not an improvisation)
1. **Premature raise / missed decision** — the two failure modes of the observer. When is a
   discussion FINAL? (Corpus verdicts are terse one-word replies — see the probe corpus below.)
   The real-dialog test measures both; the brain rule needs an explicit «wait for the
   decision-maker's word per the matrix» trigger.
2. **Conflicting decisions** (doctor says X, chief doctor later says Y): rule 5 — amended
   proposal, confirming press goes to the conclusion's owner (the doctor).
3. **Stale proposals**: a proposal nobody pressed while the conversation moved on → the next
   proposal on the same subject SUPERSEDES it (strip old buttons — the A4 analog). Define the
   subject-identity rule.
4. **Ambiguous file reference** → low-confidence proposal WITHOUT a confirm button (rule 3).
5. **Recipient resolution**: "the manager" = the girl's CURRENT assigned manager (`assigned_to`)
   at SEND time; define behaviour when unassigned/changed.
6. **Voice messages** (original ф7 scope): transcribe (Gemini — the corpus-labeling finding),
   then observe as text.
7. **Albums** (media_group_id): the conductor batches by debounce — verify an album lands as ONE
   observation unit.
8. **Self-echo**: the brain must not observe its own posts / proposals (verify the conductor's
   line source filter).
9. **Edited/deleted human messages** after the brain read them — capture is append-only; the
   proposal reflects what was read; a human corrects with words. Accept + document.
10. **General (girl-less) topic** — stays deliver-only (C26) until ф8. No observer raises there.
11. **Repeat-entry decision recording**: which event/render carries the repeat-entry ruling to
    the manager-side card — define minimally here, or explicitly defer the render to ф9 (the
    ф9 map row keeps repeat entries; do not silently duplicate).
12. **Dedup of relays**: the sent-stamp on the proposal is the guard against asking the same
    thing twice — the brain checks the topic before proposing a repeat relay.
13. **Latency budget**: debounce window + model turn; the two-tier model lever needs owner
    sign-off (LOCKED list, item 14).

## End-of-phase REAL-DIALOG test — owner mandate (2026-07-16), runs as the LAST Execute task
The owner requires a live proof on REAL dialogs before the phase closes. Method =
`others/acceptance/METHOD.md` (STEP-0 «understand code+brains+DB before testing», categories,
oracles, freshness pitfall #15: restart the bot AFTER the final brain/code edit — a fix in the
tree is not a fix in the running process). Artifacts land in
`others/acceptance/conveyor-2/observer/` (sibling of the existing `sweep/`, `verdict/`);
reusable instruments in `others/acceptance/toolkit/` (`brain_fixture.py`, `k_prompt_probe.py`,
`cost.py`, …).
**Corpus** (verified present): `others/harvest/data/messages.jsonl` (4352 real group messages,
roles in `roles.json`), `med_threads.jsonl` (319 threaded medical mini-dialogs with roles +
reply links — the prime replay source), `analysis/chief_doctor_cases.md` (all 32 chief-doctor
decision cases), `analysis/disagreements.jsonl`.
**Probes (minimum):**
1. **Silence probe** — replay ordinary threads (manager questions, nurse birth reports, banter):
   the brain must raise ZERO proposals. This is the owner's explicit «the brain must not react
   prematurely» check.
2. **Premature-cut probe** — feed a verdict thread CUT just before the decision message → must
   stay silent; then append the decision line → must raise exactly once, correctly classified.
3. **Verdict probe, group 1** — real threads ending in a voiced verdict, including terse
   one-word approvals (corpus example: message id 709307 in `chief_doctor_cases.md`) and a
   reject with its reason: correct kind, correct decision-maker honored (the chief doctor
   counts), pin + DB record + card redraw verified.
4. **Verdict probe, group 2** — a donor verdict thread: only the doctor's word counts.
5. **Repeat-entry probe** — real repeat-decision threads: the nurse's post-delivery
   waiting-period ruling (med_threads, 2025-11-28) and the chief doctor's timing/refusal
   rulings (corpus ids 706757, 709311) — raise as a repeat-entry decision (any of the three
   roles may confirm), NO reason asked.
6. **Relay probe** — a doctor question referencing a file WITHOUT a Telegram reply: the proposal
   shows the resolved file (number + attachment); after confirm the manager receives ONE message
   (caption+file); the answer comes back as a QUOTE of the proposal; the sent-stamp is appended.
7. **Rights probe** — a wrong role presses confirm on each proposal type → toast, ignored.
8. **Lab probe** — a file batch with one non-analysis item: silent slotting + one low-confidence
   raise ([edit][cancel], no confirm) for the junk file; lab board operational buttons untouched.
9. **Race probe** — press confirm while a new line lands: commits what was shown; the next turn
   raises the amendment (rule 5).
10. **Justification-policy probe (item 16, variant B)** — a reject voiced WITHOUT a reason → the
    brain asks for the reason exactly once, then proposes; `approved`/`cure_first` voiced without
    a reason → NO reason-question, records as is (plan still required for `cure_first`); a
    program switch → the brain asks why possible/not possible when not voiced.
Bulk replay of the full corpus runs OFFLINE through the brain fixture (cost-capped, `cost.py`);
the LIVE bot run (dev bot on LAB, both doctor groups + the lab group) covers the probe subset —
real model calls cost real money, keep the live set tight (the ф6 T13 precedent: live-probe only
what the belt can't prove).
**WHEN:** this test is the LAST EXECUTE task (red→green, like ф6 T13's probe-7), NOT Post-work:
Execute may fix what the test finds in the same session; Post-work starts only from «Execute
complete, gate green» and runs the quality gates on an already-proven phase. The OWNER's own live
acceptance (METHOD.md, his hands) happens AFTER Post-work as always — this phase's test is the
developer-run rehearsal that makes his acceptance boring.

## LOCKED decisions (inherited — never re-litigate)
- Big-bang: not on prod until fully ready; later-phase gaps close at their designed phase, never
  stubbed (`feedback_conveyor_no_interim_stubs`).
- Brain INSTRUCTION text English-only; code↔brain vocabularies are imported ENGLISH enums;
  interface tokens (`[[CONFIRM]]`, `[[TOAST:]]`, tool/arg names, STATE labels) stay
  byte-identical (drift-lock pins, testing.md §27). NOTE: `SYNTHETIC_CONFIRM_PRESS` dies with
  the T15 machinery (LOCKED list item 11) — remove its pin together with its code, in the same
  change.
- The ф5а conductor (`libs/flows/topic_turns.py`, CHAT_TOPIC keying) is the substrate — the
  observer builds ON it (its D5 press-gate generalizes to the rights matrix).
- The manager's potential-pipeline form-flows and cards are OUT of this redesign (unchanged UX).

## READ-FIRST
1. This file, top to bottom — the observer model IS the phase.
2. Parent design §4.23-A ф7 row + §4.17-A / §4.9 / §4.11 / §4.13 (what of it survives: storage/
   inbox needs, message standards, the tools; what dies: composer-led dialog UX).
3. `docs/system/apps/doctor/verdict.md` + `docs/system/libs/flows/topic-turns.md` +
   `docs/system/apps/lab/` (what exists that the observer reuses/removes).
4. `others/acceptance/METHOD.md` + `others/harvest/data/analysis/REPORT.md` (reality vs design)
   + `chief_doctor_cases.md` — the reality the observer must match.
5. `dev-design` (stage skill) + `dev-ai-brain` before any brain-rule drafting.

## GOTCHAS
- **PARALLEL-SESSION COMMIT SWEEP is live.** An ad-hoc owner session shares this checkout's git
  index (`dry-4-research-brief.md`, `process-observations.md`, `tooling/dry/probe/kpi.json` are
  dirty). Pathspec EVERY commit (`git add <exact files>` + `git commit -- <exact files>`), then
  `git show --stat <sha>`. Never `git add -A`.
- The `dry` gate auto-stages regen artifacts INCLUDING `tooling/dry/probe/kpi.json` — unstage it
  before any phase commit.
- Corpus facts to trust (measured 2026-07-16 over 7 months of real history): chief doctor 32
  msgs, nurse 27, gynecologist 668; med-role pairs within 60s: 7, ALL ordinary Q&A; «chief
  doctor interjects during a verdict confirm»: ZERO occurrences. The race machinery must stay
  proportionate to this reality — rule 5 is enough, do not re-grow the old variant-A complexity.
- Live probes cost real model calls — probe subset live, bulk offline (ф6 T13 precedent).
- Reviewer worktrees must be removed before repo-wide rglob drift-locks run (bit ф4).

## NOT DONE / residual (mandatory)
- **ф7 not started** — this hand-off is the seed + the owner's redesign protocol; Design writes
  the phase design.
- **LIVE ACCEPTANCE of the doctor verdict flow (ф5 9-probe suite + probe_10/11/12) still OWED,
  owner-run** — and it must now WAIT for this phase (the verdict UX it would test is being
  redesigned; testing the old composer would be wasted).
- The ф6-era deferred reviewer items live in the proposals block below — those touching the
  dialog composer die with it; those on verdict_plan/doctor_dispatch/gates survive.
- process-observations appended this session: 0 (honest zero — no rule/skill defect noticed).

## NEXT
Design — invoke `dev-design` → `docs/development/plans/<date>-conveyor-2-messaging-design.md`
(the observer phase design + the parent amendment note).

## OUT of scope
- ф8 (triage §4.17-B + smart buttons §4.17-C + girl-less shelf §4.19 — NOTE for its Design: the
  observer model likely shrinks §4.17-C), ф9 (program questions §4.14 — the repeat-entry RENDER
  may be deferred there, see edge case 11).
- Conveyor-3 treatment execution.
- The manager's potential-pipeline flows/cards UX.
- Deployment (owner big-bang). Do NOT merge to `main`.

## ⚠️ Owner — proposals (carried from ф6 Post-work; owner decides)
- **code-simplifier refactors (5, verified-green then reverted with its worktree):** shared
  `_dispatch_lock()` async-CM in `doctor_dispatch.py`; split `compute_verdict_plan`'s C901 loop
  (`_apply_started_mark`/`_apply_done_mark`); `VerdictPlanState.both_doctors_remaining` property;
  type `_resolve_plan_stamp` events param (`Iterable[CandidateEvent]`, drop `type: ignore`); PEP8
  blank line in `submenu_handler.py`. All touch bug-№1 files → apply together with it.
- **pr-test-analyzer coverage gaps that SURVIVE the redesign:** pure-donor / dual-program
  `flight_cause` arming defaults; `doctor_forward_stuck` / `no_primary_send` escalation paths;
  `expected_line_for_snapshot` real-snapshot extraction; `record_donor_answer` `case is None`
  refusals; `_rebuild_rounds` with a still-open latest round; `verdict_plan_hint` `text_uz or
  text_ru` UZ-fallback. (The dialog-runner/confirm gaps die with the composer.)
- **comment-analyzer rot notes:** `case_repo.py::verdicts_committed` implicit `ORDER BY id`
  latest-wins — add a guard comment/test; `doctor_dispatch.py:1-11` docstring's pre-existing
  «T15» (ф5а-era) now ambiguous — prefix it with its phase tag.
- **Pre-existing debt (NOT ф6/ф7 blockers):** `action_blocked_popup` unregistered in
  logging-events; repo-wide ~41 E501/B008/F401 in older files.
- **applied-sync (ф6, after-the-fact review):** `timezone.md` CALENDAR-strip row; `main.md`
  lifespan boot-helper rows proposal.
