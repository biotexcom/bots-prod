# Hand-off — conveyor-2-fix-2 (group dialog — the F2-53 mechanism)

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-2".
**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (READ FIRST —
§4.0 standards layer · §4.2 fix-2 detail · §4.6 reconciliation table · §4.7 riders R1–R3).
**Plan:** — not written yet (this phase STARTS at Plan — one shared design, LOCKED).

## Checklist
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
fix-2 «group dialog» — the second of FIVE phases over the conveyor-2 acceptance fix
ledger: the eight F2-53 points become the engine contract (free-form questions with NO
buttons; ONE final message with a single blue «Подтвердить», no cancel; button lifts when
someone writes after it and the brain re-judges on the full picture; 2+ file albums never
carry the button — it follows as its own message; bot messages in groups are NEVER
deleted — the old ✅/✏️/◀ proposal cards RETIRE). Satellites: F2-12 `[[REPLY:#id]]`
marker · F2-45 speech composer (icons via `SpeakerRole`) · F2-49 lab-General→manager
route (verify C26 carries it) · F2-52 reply-on-file seams · F2-61 service-message
cleanup · F2-06 `DONOR_ANSWER` kind + unknown-kind default flips VERDICT/confident →
CLARIFY/unsure. Scope: `libs/flows/brain_dialog.py` + `topic_turns` +
`observer_proposals` + both group surfaces (design §4.2).

## LOCKED decisions
- 5 phases, order rails → group dialog → lab board → doctor delivery → manager+four-cases
  (owner «5 давай», 2026-07-24) — never re-litigate the slicing.
- ONE design serves all phases; fix-2 goes STRAIGHT to Plan referencing design + ledger;
  a new Design session only on a genuine decision hole.
- Belt escalation contract: silent in-turn retry → still unbacked → exactly ONE
  error-topic page. Never page-first, never a stream.
- Groups get NO thinking placeholder at all (F2-47, shipped in fix-1).
- Riders R1–R3 bind every fix phase: the Plan carries ALL tests + user-facing texts
  VERBATIM; contradiction-first sweep before touching a brain-adjacent rule; the
  belt-coverage map `tests/test_belt_coverage.py` is LIVING — a phase that adds or
  changes a mandatory brain duty edits `BELT_ROWS` in the SAME commit.
- Standing rule: brains change ONLY at the Conveyor-5 polygon; fix phases write contract
  texts into `docs/development/conveyor-5-brain-case-bank.md`, never into `ai/**`.
  fix-2's case-bank duties are listed at design §4.2 end (reply-marker vocabulary ·
  «smart reply» judgment rule ДОП-3 · question/confirm voice · button-return semantics ·
  the F2-53 8-point brain-facing contract).
- `can_delete_messages` for F2-61 is ALREADY GRANTED — owner's word 2026-07-24 +
  live `getChatMember` verification the same day: doctor_1 `-1004395148425`, doctor_2
  `-1004349282840`, lab `-1004370414350`, all `administrator` with
  `can_delete_messages=True` + `can_manage_topics=True`. NO owner prerequisite remains.
  (`forum_topic_created` is API-undeletable — excluded by design.)

## SCOPE of next step (Plan)
Invoke `dev-plan`. Write the TDD plan for design §4.2 over
`docs/development/plans/2026-07-24-conveyor-2-fix-2-plan.md`: engine contract changes in
`libs/flows/brain_dialog.py` / `brain_markers.py` / `topic_turns.py` /
`observer_proposals.py`, both group surfaces (`apps/doctor/features/dialog/`,
`apps/lab/features/dialog/`), the `_classify_reply` family (F2-06), the retirement of
proposal cards/popups/delete-at-press (reconciled §4.6). Rider R1: every test + every
user-facing string verbatim IN the plan.

## READ-FIRST
1. Design §4.2 + §4.6 (the retire list — what the old proposal-card world loses) + §4.7
   riders. §4.0 for what «standardize» means mechanically.
2. `tests/test_belt_coverage.py` (12 rows) + `tests/test_brain_text_boundary.py` — the
   two LIVING registries fix-1 created; fix-2's new duties add rows in the same commit
   as the behaviour.
3. `libs/flows/brain_markers.py` — the ONE marker grammar; F2-12 `[[REPLY:#id]]` is a
   new `*_PREFIX` + `split_*_line` one-liner wired into `parse_reply_markers` (the
   card's extension recipe); the scrubber covers any new `[[UPPERCASE` marker for free.
4. `others/acceptance/conveyor-2/conveyor-2-fix.md` (gitignored, LAB-only) — the F2 fix
   ledger with full narratives behind each F2-xx id.
5. `.claude/rules/testing.md` §1 — `pytest tests/` is the one canonical green command.

## GOTCHAS (inherited from fix-1 — they will fire again)
- **Three repo gates fire on ordinary work; run them EARLY.** (a) a new public `libs/`
  module → dry card + `uv run python -m tooling.dry.symbols.build_symbols` in its own
  commit; (b) the 250-line skill/command house cap + the 1000-line file cap, allowlists
  SHRINK-ONLY (`brain_dialog.py` sits just under the cap — big additions may force
  another verbatim module split, the `brain_markers.py` precedent); (c) `container.get`
  per-file pins + the handlers.md §2 five-`FromDishka` cap. Habit from fix-1's
  self-review: run `pytest tests/tooling/ tests/test_skill_size_drift.py
  tests/test_rule_guards_drift.py` right after creating any new module.
- `noqa` counts for C901/PLR0912/PLR0913/PLR0915 are a shrink-only ratchet — extract,
  never suppress.
- Marker symbols import from `libs/flows/brain_markers.py`, NOT `brain_dialog` (only
  `parse_reply_markers`/`scrub_marker_fragments`/`split_silent_line` are re-imported
  there for its own use).
- Marker parse ORDER is a contract: value markers FIRST, `[[CONFIRM]]` LAST (F2-16 —
  three live confirms were lost to the old order). Never "simplify" the sequence.
- The F2-12 reply-id validation precedent is `authorized_by_message_id` (foreign id →
  ignore + WARN), per design §4.2.
- `DoctorBoardService`, `DoctorDispatchService`, `SendService` carry `__slots__` — patch
  methods on the CLASS in tests, never the instance.
- The engine's group sends ride `GroupSender` (F2-21, fix-1) — `TelegramRetryAfter`
  stays ITS alone; the session-level `TelegramTransientRetryMiddleware` retries only
  idempotent methods (never send-class) — read the `libs.telegram.transient_retry` dry
  card before adding ANY hand-rolled retry.
- Root conftest runs `stamina.set_testing(active=True)` → retry-behaviour tests wrap in
  `with stamina.set_testing(True, attempts=3):`; the configured constant itself is
  pinned separately (`test_retry_attempts_constant_is_pinned` — the shadowing trap).
- Comments must NOT cite ephemeral design sections («grill §5.3»-style) — the design
  file dies at fix-5's Post-work; inline the invariant text and cite F2-xx ids or shas
  (journaled as `repair 148`, third-repeat).

## NOT DONE / residual (mandatory)
- Nothing of fix-2 is started — this is a fresh seed; no stage ticked.
- Inherited residuals living at OTHER phases: F2-21's ✅ confirm path still builds
  `BrainTurnDeps` without `group_sender` (five-dep cap + container.get pin — slot:
  fix-4); doctor fallback string RENDER — fix-4 by design (plan clarify 5), no interim
  stub.
- journaled observations this (Post-work) session: 1 — `repair 148` (third-repeat:
  ephemeral design-section citations in code comments; candidate rule recorded).

## Self-review (mandatory)
- Seed written from design §4.2 + the fix-1 hand-off's inherited-gotcha list + the
  fix-1 Post-work findings (three repo gates, marker import home, retry-test shadowing,
  citation-rot rule). MISS risk I could not close from here: whether C26's deliver-only
  design really carries the F2-49 lab-General→manager route — §4.2 says «verify, add if
  missing»; the Plan session must actually grep the C26 path, not trust the seed.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-24-conveyor-2-fix-2-plan.md`.

## OUT of scope
- Phases fix-3..fix-5 (their rows sit in the backlog).
- Any `ai/**` brain edit (polygon-only; the case bank is the carrier).
- The Sonnet→Opus builder switch (F2-17 — Conveyor-5 bake-off validates it).
- F2-69's six deferred topics; Conveyor-3/4 mechanics.
