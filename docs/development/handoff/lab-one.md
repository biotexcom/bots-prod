# Hand-off — lab-one

**Backlog row:** `docs/development/backlog.md` → medtrack → "lab-one".
**Design:** `docs/development/plans/2026-08-03-lab-one-design.md` (READ FIRST — the full spec).
**Part-C seed (evidence record):** `docs/development/plans/2026-08-01-identity-findings-seed.md`.
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `48a8f8ee7`
- [ ] Plan · commit ``
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
ONE merged phase (owner 2026-08-03) rebuilding the lab surface in three parts: PART A — the
girl-topic's life (unified 5h/48h deletion timer, no instant kills, no resurrection, brain
conduct + mechanical relay-duty check, General-thread manners, first-accepted
reschedule/cancel wall); PART B — fast quiet intake (Gemini prefetch per file at capture,
CODE slotting via a new pure matcher, exceptions-only conversational Claude, code-closed
collection, ✅-receipt UX, big-video transport fix); PART C — identity hardening (candidate
coverage guard, digits-only phone wall, doc_type enum schema).

## LOCKED decisions
- Timer = sweep-computed predicate per 15-min tick, NOT armed Redis timers (`arm_delete_timer`
  stays unused) — the 5h clock resets/holds dynamically (design D1).
- Unanswered-exchange predicate reads `observer_proposals` + `delivered_refs` (libs,
  thread-keyed), never the potential-side fold (D2).
- Relay-duty check lives at the RUNNER seam with claim-guard's one-retry-then-loud
  contract — the tool-less dialog surface gives Stop hooks no context channel (D3).
- Slotting matcher is conservative dictionary+threshold code; ambiguity ESCALATES to the
  one conversational operator; acceptance gate = zero false-accepts on the №24 labeled
  corpus (D4).
- All-normal collected summary: system line → operator turn → `[[FACTS:]]` → code calls
  `mark_collected`; F2-59 belt untouched (D5 — owner saw the fork twice, no veto; 🟡
  post-hoc veto right stands).
- Lab read route is Gemini-ONLY; Claude eye leaves the lab arm only (D6, owner's word).
- Phones stored as DIGITS ONLY everywhere, forever (owner 2026-08-03 «да, оставляем
  цифры»); the phase edits his `others/acceptance/` seed too; «+» is added only at a
  future external API's own boundary if one ever demands E.164. DB CHECK wall on
  `contact_phones` + `contact_phones_trash` with in-migration data cleanup.
- ✅ reaction = receipt at ARRIVAL, never a verdict (D8). Turn budget 6 (D9). Certain
  rejections keep code status lines; only unreadable/unknown-whose/disputed/non-analysis
  reach the brain (D10).
- Owner's 2026-08-01 seed rulings are all preserved verbatim in the design — never
  re-litigate 5h/48h numbers, the 48-over-24 choice, «только лабораторию», big-bang rules.

## SCOPE of next step
Plan the whole phase (one plan, owner's one-phase order; sequence A→B→C internally with
checkpoints). Verify BEFORE tasking: (1) the two named engine assumptions — FACTS parsed
on SILENT turns (`parse_reply_markers` path) and PostToolUse hook receiving tool RESULT
payloads (design §4.14/§4.21 + G5 — each gets a unit-probe task FIRST); (2) the Gemini
client's native 429 retry config (`_EXTERNAL_RETRY_REGISTRY` row); (3) prod compose
local-Bot-API preconditions (spec §9c); (4) `test_perception_contract.py` compatibility
with the schema upgrade. Migration number: 021 is TAKEN by an undeployed one — pick free.
Context7 full-API sweep at Plan per the standing owner rule (aiogram reactions API,
google-genai schema types).

## READ-FIRST
1. `docs/development/plans/2026-08-03-lab-one-design.md` — the full spec; §3 table maps
   1:1 onto §4 sections; §5 G1–G10 carry the risk fates the plan must respect.
2. `docs/system/apps/lab/intake.md` + `general-board.md` — the CURRENT behaviour truth
   the design diffs against (both get rewritten at Execute).
3. `apps/lab/services/lab_intake_service.py` + `slotting.py` — the pipeline being
   re-shaped; `apply_slotting` and its tests are the UNTOUCHED authority.
4. `apps/lab/features/dialog/runner.py` — the seam the relay-duty check and the summary
   turn both land on.
5. `docs/development/conveyor-5-brain-case-bank.md` C33–C40 — the principles the brain
   rewrite and the new bank cases (§4.9) build on.

## GOTCHAS
- `last_activity_at` is touched ONLY by `open_topic` today — the timer is wrong until the
  four new touch sites land (design §4.1 enumerates them; drift-lock them).
- The F-Z4a rebuild branch must die ONLY for CLOSED rounds — open rounds keep lazy
  rebuild (F2-32); a blanket delete breaks the 12h-idle path.
- Board-card divergence by close reason is UNTOUCHED (reschedule deletes the card, close
  tombstones) — only the TOPIC gains the tail; don't "unify" it.
- `record_analysis`/`mark_collected` MCP registration drops but `record()` /
  `mark_collected()` service methods stay as code write-paths — the drift-locks around
  `_ACCEPT_VERDICTS` / F2-59 belt / УЗИ gate must keep passing untouched.
- `could_not_process` has 29 repo-wide sites but only the LAB intake one dies — the
  symbol stays for other surfaces (path-grep at Plan per dev-plan §3).
- aiogram `download_file(timeout=30)` is a SEPARATE default from the session's 60s —
  verified from installed 3.29.1; the fix targets the download calls, not the session.
- In local Bot API mode there is NO HTTP fallback: a volume/path mismatch raises
  `FileNotFoundError` — the dev-parity work must keep `TG_BOT_API_DIR` ==
  `LAB__BOT_API_WORK_DIR` (the shipped dev-setup rule).
- Vertex has NO quota number to verify (DSQ, verified 2026-08-03) — the plan builds OUR
  belts (semaphore default 10 + SDK retry + global-endpoint knob), not a quota check.
- The General-guard hint language is mechanically per-writer already (`_t` under
  LangMiddleware) yet the owner OBSERVED a wrong language live — plan the uz/ru writer
  unit test AND a live acceptance check; do not assume the code reading closes it.
- The design names exact refusal-sense strings for ProducerMsg (machine-facing English);
  user-facing wording is ALWAYS brain-composed — never turn a sense line into a template.
- Backlog warns migration number 021 is occupied by an undeployed migration.

## NOT DONE / residual (mandatory)
- Plan not written; no code, no migration, no brain text authored — Design only.
- The two engine assumptions (FACTS-on-SILENT; PostToolUse result payload) are UNVERIFIED
  — deliberately deferred to Plan's first unit-probe tasks (design G5).
- Panel alias dictionary NOT built — Execute task against the №24 corpus (4352 msgs).
- Prod pre-audit SELECT for the phone CHECK migration not run (Execute, before any deploy).
- Live verification of the General-hint language not run (needs a live group session).
- New bank case numbers (C41+) not assigned — Execute, against the bank's then-current tail.
- Selfheal observations journaled this session: 0 — honest zero; nothing tripped (the
  worktree/claim frictions of this morning belong to the prior session's records).

## Self-review (mandatory)
- MISS caught in-session: §4.22 briefly claimed «owner authorized» before his word existed
  — corrected before presenting; habit: never write approval into a doc ahead of the chat.
- MISS caught in-session: agents' external citations initially trusted unopened; the two
  design-critical facts were then re-verified from installed packages (aiogram 3.29.1
  source, google-genai 2.10.0 fields) — habit: installed-source beats URL for SDK facts.
- SIMPLER: the dry card shards were read in two serial Bash calls; one batched read would
  have saved a round-trip — minor time leak, noted for the next Design.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-08-03-lab-one-plan.md`.

## OUT of scope
Doctor-side topics/guard/flags (`engine-turn-policy` row) · selfheal 262 · C39/C40
brain-text cures (bank vehicle) · identity-layer person table · manager/doctor vision
routes' Claude fallback · ANY deploy (big-bang + DEPLOY-ORDER F2-23 stand).
