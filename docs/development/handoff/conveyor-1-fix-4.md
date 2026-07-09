# Hand-off — conveyor-1-fix-4

**Backlog row:** `docs/development/backlog.md` → medtrack → "Конвейер-1-fix-4".
**Design:** `docs/development/plans/2026-07-09-conveyor-1-fix-4-design.md` (READ FIRST — the full spec).
**Plan:** — not written yet

## Checklist
- [x] Design · commit `581d4631` · §4.5 amendment (owner-approved) — see the amendment commit in git log
- [ ] Plan · commit `<hash>`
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
- Design forks (design §2, closed with owner's «close the phase entirely»
  mandate): #1 = DB arm (LAB_MESSAGE `direction=="manager"`) + NEW
  `ToolSignals.deliver_committed` code-set flag for the general (event-less)
  deliver — NOT a seatbelt exemption keyed off model output; #7 =
  renderer-side chain-chase (heals historical prod rows) — writers and the
  fold `previous_event_id` contract untouched; #9 = raise in
  `PassportApplyService.apply` (single choke point), tool translates to a
  brain refusal.
- #5а mechanism (E2E-probe-proven through the REAL `ClaudeVisionReader`):
  root cause = headless Read-permission denial outside the brain cwd («Claude
  requested permissions … but you haven't granted it yet» → denied-tool
  retries burn the turns) + the JSON preamble (`_NEUTRAL_PROMPT`) existing
  ONLY in the Gemini eye. Fix = `ClaudeProcessManager` passthrough
  `add_dirs` (settings-derived: tempdir + Bot API work dir) + the preamble
  extracted to a shared `libs/vision/` constant and prepended by BOTH eyes.
  Probe C: `doc_type=passport, parse_ok=True`, `num_turns=2` — inside cap 3.
- #5б mechanism (SPIKE-proven, SDK 0.2.95): streaming-input content blocks —
  `image` (base64) for image/* + montage JPEG, `document` (base64 pdf) for
  PDFs; `ClaudeProcessManager.send` gains optional `media:` kwarg, plain-string
  behaviour byte-identical when absent; the shared preamble applies here too;
  agentic-Read path KEPT as the oversized-file degradation (image > 3.5MB raw
  / pdf > 30MB → disk-path prompt, healed by #5а).
- Claude eye stays OFF `llm_usage` accounting (owner 2026-07-03) — unchanged.

## SCOPE of next step
Plan the 10 items as TDD tasks (design §3 table, §4 details; Execute order
5 → 1 → 6 → 7 → 8 → 9 → 2 → 3 → 4 → 10). Code files: `producer_outcome.py` ·
`mcp_producer_tools.py` · `libs/llm/mcp/registry.py` · `producer_dialog.py` ·
`libs/flows/brain_dialog.py` (comment) · `libs/providers/vision.py` ·
`libs/llm/engine/claude_process_manager.py` · `libs/vision/claude_reader.py` ·
`handlers/card.py` · `render/main_card.py` · callbacks module (new frozenset) ·
`advisor_context.py` · `passport_service.py` · potential errors module ·
`templates/main_card.py`. Brain files: `8-producer.md` · lab-operator
`CLAUDE.md` (§4.2–4.4 wordings). Rules sync: `timezone.md` registry row
(applied-sync exception, design §4.8).

## READ-FIRST
1. The design §4 — every item carries verified root cause + file:line + fix +
   test; §5 grill mitigations are DESIGN REQUIREMENTS (full-list chain index,
   behavioural drift-lock, size guard, tz-aware fixtures, direction filter).
2. `others/spike_fix4_direct_image.py` + its inline results (gitignored) — the
   exact working content-block shapes for #5б; copy the block JSON from there.
3. `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py:384-501`
   — the confirm/outcome wiring #1 hooks into (`outcome_box`, `outcome_ok`).
4. `apps/potential/services/advisor_context.py` — `_DATE_KEYS` comment contract
   + `_current_cycle` (the slice #7's index must NOT be built from).
5. context7 sweep at Plan (standing gate): claude-agent-sdk streaming-input +
   ClaudeAgentOptions; aiogram callback_answer for #6's handler test.

## GOTCHAS
- **#1:** the general deliver writes NO event (C26) — a DB-only fix false-fixes
  half the bug; the direction filter is mandatory (lab-direction LAB_MESSAGE
  rows arrive concurrently, not confirm-gated); set `deliver_committed` BEFORE
  the event append (delivered = truth even if the append crashes); do NOT
  reuse `delivered_message_id` (existing duplicate-reply-suppression consumer).
- **#5:** single-message mode does NOT support attachments — streaming-input
  generator is required; `document` block is spike-proven but NOT in CLI docs
  → keep the disk-path degradation; suite never spawns a real CLI
  (testing.md §25) — the real proof is the broken-Gemini live run
  (`runs/2026-07-09_fix-2b-3/artifacts/run_dev_brokengem.sh` + raster form).
  Do NOT raise `max_turns` (owner) — at cap 8 the denied model still never
  read the file; `@filename` prompt embedding probe-REFUTED for out-of-cwd
  files; `add_dirs` must come from settings, not hardcoded paths — a missed
  dir re-creates the disease with green tests (grill §5.3a). Probe scripts:
  `others/spike_fix4_direct_image.py` + `others/spike_fix4_agentic_turns.py`.
- **#6:** `_blocking_popup` only runs for `_TRACK_ACTIONS` (card.py:161) — the
  RETURN_TO_QUEUE arm (:384) needs its OWN AGE_STOP check; TRANSFER's guard
  lives in a separate handler (:456, modal alert — pre-existing, out of scope).
- **#7:** chain index from FULL `card.events`, not `_current_cycle` slice
  (cross-cycle parents are legitimate); bounded walk (visited set, ≤10 hops).
- **#8:** night-event test fixture MUST be tz-aware UTC (naive → astimezone
  uses the machine tz → flaky off-UTC).
- **#9:** the strict rule also refuses a dob-less RE-read of a known passport
  (deliberate: an unreadable read must not refresh passport freshness).
- **#10:** exact owner wordings in design §4.10 (note «не колется», not the
  current «не колют»); grep qa-assistant manager skills for the old strings.
- Parallel-session hazard (observations 2026-07-09): stage with explicit
  pathspec; `git add` and `git commit` in SEPARATE Bash calls.

## ⚠️ Owner — proposals
- applied-sync (planned at Execute, design §4.8): `timezone.md` gains the
  advisor-HISTORY row in the same change — per the registry's own sync clause.
- process-observations this session: 2 appended (seed-language rule-conflict ·
  pre-mortem-skill/design-grill mismatch) — retro fuel, no action needed now.

## NOT DONE / residual
- Design NOT reviewed by the owner item-by-item EXCEPT #5 — the owner
  personally drove the #5 amendment (probes A/B/C, «не подымаем turns»,
  «вноси и комить»); the other HOW-forks (§2) await his eyes at Plan review
  or on demand.
- No unit test can pin the brain behaviours (#2 «эта пятница», #3 not-УЗИ
  label, #4 Latin transliteration) — verification is the next live acceptance
  (O3 re-run · R2 re-run · trail retro-scan), listed per item in the design.
- The «why 3 turns weren't enough» question is now CLOSED (permission-denial
  retries — probes + official agent-loop doc + field reports), but the exact
  Bot API work-dir path for `add_dirs` on prod-like setups is settings work
  for Plan/Execute (`TG_BOT_API_DIR`/`LAB__BOT_API_WORK_DIR`, dev-setup.md) —
  not pinned in the design.
- Probe/spike scripts left in `others/` (gitignored, cited by design §4.5) —
  not repo-tracked by design.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-09-conveyor-1-fix-4-plan.md`.

## OUT of scope
WAITING_* stranded-button catch-all (pre-big-bang backlog block) · general-topic
DB event home (Конвейер-2) · TRANSFER modal-vs-toast · Claude-eye llm_usage
accounting · any deploy (prod pre-big-bang).
