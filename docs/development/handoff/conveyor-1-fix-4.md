# Hand-off — conveyor-1-fix-4

**Backlog row:** `docs/development/backlog.md` → medtrack → "Конвейер-1-fix-4".
**Design:** `docs/development/plans/2026-07-09-conveyor-1-fix-4-design.md` (the WHY/WHAT spec).
**Plan:** `docs/development/plans/2026-07-09-conveyor-1-fix-4-plan.md` (READ FIRST at Execute — the
zero-context task list; it embeds every design decision).

## Checklist
- [x] Design · commit `581d4631` · §4.5 amendment (owner-approved) `9cf06ffa`
- [x] Plan · commit `1b52329a`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Round-4 of the Конвейер-1 fixes: the 10 open findings of the fix-2a and
fix-2b+fix-3 live acceptances. Two HIGH (broken Claude vision fallback ·
false "failed" banner after a delivered lab question), three MED (red
«В обзвон» without a popup · HISTORY "rescheduled to ?" · HISTORY dates in
UTC), five LOW (dob-less passport belt · 3 brain-text rules · 2 popup texts).
Prod is pre-big-bang — NO deploy from this phase.

## LOCKED decisions
- Owner decisions per item (seed + amendment, 2026-07-09) — never re-litigate:
  #5 = permissions+preamble NOW, direct image NEXT, broken-Gemini live verify
  MANDATORY, and **turn cap STAYS 3 — owner: «не подымаем» (the seed's raise
  step was probe-refuted as a false fix)**;
  #6 block «В обзвон» on AGE_STOP + drift-lock worth more than the fix;
  #9 strict "unreadable passport is not accepted"; #10 exact popup wordings.
- Design forks (design §2): #1 = DB arm (LAB_MESSAGE `direction=="manager"`) +
  NEW code-set `ToolSignals.deliver_committed` for the event-less general
  deliver; #7 = renderer-side chain-chase over the FULL event list; #9 = raise
  in `PassportApplyService.apply` (single choke point) → tool refusal.
- #5а/#5б mechanisms: `add_dirs` passthrough (settings-derived) + shared
  `libs/vision/prompt.py` preamble; `send(media=…)` streaming-input blocks
  with the size-guard degradation (image 3.5 MB / pdf 30 MB) to the agentic
  disk-path prompt.
- Plan-stage pins (Clarify log — treat as decided): `MediaAttachment` lives in
  `claude_process_manager.py` (no new libs module); Bot API work dir joins
  `add_dirs` ONLY when `settings.lab.bot_api_base_url` is non-empty;
  `on_transfer_screen` closure KEEPS its name (registration-order test) and
  delegates to the extracted `handle_transfer_screen`; media prompt generator
  is built FRESH per `query()` attempt (single-use).
- Claude eye stays OFF `llm_usage` accounting (owner 2026-07-03) — unchanged.

## SCOPE of next step
Execute the plan's 18 tasks IN ORDER (they already follow the design's
5→1→6→7→8→9→2→3→4→10 item order): TDD per task, one commit per green task,
snippets in the plan are copy-ready with the REAL test-harness signatures.
Task 18 is the closing gate: full suite + `/lint` + the MANDATORY live
broken-Gemini run (5в) + knowledge-sync of 4 system specs + this hand-off.

## READ-FIRST
1. The plan — top to bottom before Task 1 (Global constraints + Clarify log
   carry the decisions the tasks assume).
2. Design §4.5 + §5 for the vision items' root-cause background (probes A/B/C).
3. `others/spike_fix4_direct_image.py` (gitignored) — the proven content-block
   JSON; Task 5's snippet already embeds it.
4. `tests/apps/potential/scenarios/test_producer_dialog_e2e.py:40-155` — the
   E2E harness Task 10 extends (`_seed_lab`/`_seed_girl`/`_brain`).

## GOTCHAS
- **All plan snippets use verified signatures** (`_service(events_after=…)`,
  `_event(id_=…)`, `_link_args()`, `_fake_query`) — do not "fix" them back to
  invented shapes.
- **#1:** the general deliver writes NO event (C26); set `deliver_committed`
  BEFORE the event append; do NOT reuse `delivered_message_id`; the module
  docstring «ToolSignals is never touched» is STALE — Task 9 updates it.
- **#5:** suite never spawns a real CLI (testing.md §25) — the real proof is
  Task 18's live run (`others/acceptance/conveyor-1/runs/2026-07-09_fix-2b-3/
  artifacts/run_dev_brokengem.sh`); do NOT touch `max_turns`; `document` block
  is spike-proven but absent from CLI docs → the agentic degradation stays.
- **#6:** `_blocking_popup` runs only for `_TRACK_ACTIONS` — the
  RETURN_TO_QUEUE arm needs its OWN AGE_STOP check FIRST (plan Task 11);
  TRANSFER's guard already exists in its handler; paint assert pins
  `frozenset - keyboard == {PERIOD, ANALYSES}` (stale-keyboard pair).
- **#7:** chain index from FULL `card.events`; bounded walk (visited set,
  ≤10 hops); copy the payload (`dataclasses.replace`) — never mutate in place.
- **#8:** the advisor test files are ALREADY tz-aware UTC — Step 4 is a grep
  verification, not a rewrite.
- **#9:** TWO existing tests conflict with the strict rule —
  `test_apply_dobless_reread_keeps_existing_dob` (replaced) AND
  `test_apply_name_without_patronymic` (gets a real dob).
- **#16:** the lab-operator brain edit must keep the
  `test_lab_operator_brain_drift.py` substring anchors (record-first + intent
  fork) in their current order — insert, don't rewrite.
- Parallel-session hazard: stage with explicit pathspec; `git add` and
  `git commit` in SEPARATE Bash calls; re-check `git status` before commit.

## ⚠️ Owner — proposals
- applied-sync (planned, lands at Execute Task 13): `timezone.md` gains the
  advisor-HISTORY row in the same change — per the registry's own sync clause.
- applied-sync (this session): backlog row description corrected — the
  probe-refuted «поднять лимит СРАЗУ» seed phrase replaced with the
  owner-approved amendment wording (permissions+preamble, cap stays 3).
- process-observations this session: 1 appended (backlog-row decision text not
  covered by the hand-off sync clause) — retro fuel, no action needed now.

## NOT DONE / residual
- No code written this session — Plan only; every RED probe ran against live
  code (evidence in the plan's RED-fixture section + `ledger.md`).
- The design's HOW-forks (except #5) still await the owner's eyes on demand —
  the plan implements them as designed (owner mandate: close the phase).
- No unit test can pin the brain behaviours (#2/#3/#4) — verification is the
  next live acceptance (O3 re-run · R2 re-run · trail retro-scan), wired into
  plan Task 18 Step 4.
- Task 18's live run needs the LAB dev bot + local Bot API container up — if
  unavailable at Execute time, it is written NOT DONE there, never claimed.
- Probe/spike scripts remain in `others/` (gitignored) — by design.

## NEXT
Execute — invoke `dev-execute` → work through
`docs/development/plans/2026-07-09-conveyor-1-fix-4-plan.md` Tasks 1–18.

## OUT of scope
WAITING_* stranded-button catch-all (pre-big-bang backlog block) · general-topic
DB event home (Конвейер-2) · TRANSFER modal-vs-toast · Claude-eye llm_usage
accounting · any deploy (prod pre-big-bang).
