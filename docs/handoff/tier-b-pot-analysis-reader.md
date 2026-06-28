# Hand-off — medtrack/TIER-B-POT (потенциальные analysis reader — values + deviations)

> Cross-session hand-off for the `TIER-B-POT` phase. A fresh `/clear`'d session reads
> THIS file first, then acts. Updated + committed at the end of every cycle step;
> deleted at Post-work completion. Backlog row: `.claude/rules/development-plan.md` →
> ### medtrack. This file is freely editable + auto-committed (no asking).
> SEEDED at LAB2d Post-work completion (owner picked TIER-B-POT as the next phase) —
> NOTHING is ticked yet; the first step is Design.

## Progress
- [ ] Design    → `superpowers:brainstorming` → write `docs/plans/2026-06-28-tier-b-pot-analysis-reader-design.md` (phase-specific; the existing doc is the UMBRELLA)
- [ ] Plan
- [ ] Execute
- [ ] Post-work
- Backlog: `.claude/rules/development-plan.md` → ### medtrack (READ the whole file per its mandate)
- Umbrella design (concept, decompose): `docs/plans/2026-06-27-tier-b-analysis-reader-design.md`
- Parent design: `docs/plans/2026-06-18-lab-system-unified-design.md`; build spine: `docs/plans/2026-06-25-medtrack-conduit-reuse-plan.md`

## NEXT — Design
Clean session. `.claude/rules/development-plan.md` § Cycle step 1 — READ the WHOLE
`development-plan.md` + `CLAUDE.md` first. Then run `superpowers:brainstorming` to
write `docs/plans/2026-06-28-tier-b-pot-analysis-reader-design.md` — the PHASE-specific
design (the `2026-06-27-...` doc is the cross-project UMBRELLA, not this phase's design).
The design MUST already draft BOTH specs of every touched feature (manager-facing
behaviour — every screen + EVERY outcome — AND the system changes). → handoff → `/clear`.

## WHAT this phase is (from the umbrella design)
The ONLY genuinely-new Tier-B phase. Today потенциальные does NOT read analyses at all
(`AnalysesState` 🧪 tracks only the STAGE: appointment / submitted / closed / reschedule).
TIER-B-POT adds the wiring so that when a manager drops an analysis file on a contact, the
bot READS it, extracts the per-parameter values, flags deviations (above ↑ / below ↓ the
norm printed ON the document), SHOWS the manager what is out of range, and PERSISTS the
result to `candidate_events.payload` (jsonb). It REUSES the existing `read_file` vision
brain (`docs/libs/vision/document-reader.md`) verbatim — no new reader is built.

## LOCKED owner decisions (umbrella design — do NOT re-litigate in Design)
1. **Normalizer = single SMART front door (2026-06-27).** No separate deterministic
   file-drop caller. The potential-normalizer is the one entry; `read_file` is ALWAYS one
   of its MCP tools and the normalizer DECIDES ITSELF whether to call it. Flow: input
   (text and/or 1-2 files) → triage from CHEAP signals (caption/context): question/note →
   answer; looks like an analysis → call `read_file`; UNSURE → ASK the manager (cheap, safe).
2. **Budget guard is the dominant risk (NOT memory).** Tier-B reads bill the SEPARATE
   $200/mo Agent-SDK pool (`CLAUDE.md` § Claude budget). MUST: never re-read a file
   (dedup by `file_unique_id`, read-once, store the result); ONE Opus vision pass per file
   ("glance" + "deep read" are the SAME single `read_file` call — it classifies analysis/not
   AND extracts in one pass); batch + cap concurrency (existing semaphore); a per-surface
   KILL-SWITCH to disable Tier-B if the pool burns; check the "Agent SDK" Usage line after go-live.
3. **Storage = jsonb in `candidate_events.payload`** (new for potential; lab already uses
   `Slot.parameters`). Adding a payload key is safe; removing/renaming needs a graceful
   fallback period (`database.md` §20).
4. **Reference ranges come from the document, NOT a hardcoded table** (norms vary by sex /
   trimester — the real ОАК sample has trimester-specific ESR norms). Flag only against the
   printed reference.

## READ-FIRST (Design step)
- `.claude/rules/development-plan.md` (END TO END) + `CLAUDE.md`.
- Umbrella design `docs/plans/2026-06-27-tier-b-analysis-reader-design.md` (this phase's source).
- The reused brain `docs/libs/vision/document-reader.md` (already extracts value/reference/flag).
- Potential surface: `potential/` (`AnalysesState` 🧪, `candidate_events`), the normalizer
  (`ClaudeProcessManager` / `LLMNormalizer` wiring), `docs/potential/` specs for style.
- Relevant skills (decide per the skill list in development-plan.md § Skill checklist).

## OUT of scope (umbrella design §"Out of scope")
- **Lab Tier-B** — ALREADY BUILT end-to-end (brain + `record_analysis parameters` +
  `Slot.parameters` + `deviations()`); the only remaining lab piece is DISPLAY, which folds
  into **LAB3**, not here. No separate "Tier-B lab" phase.
- **Tier-A routing** (which analysis → slot) — documents already work; video routing was LAB2d.
- **Acting on deviations** (advice / escalation) — later; Tier-B only EXTRACTS + SHOWS.
- **Level Б** (the bot's OWN video opinion / agree-disagree with the узист) — PARKED (needs
  real УЗИ vision + compare + accuracy guards + clip validation).
- **No deploy master→main** while dependent brains are unwired (global medtrack constraint).

`NEXT:` Design — clean session, `development-plan.md` § Cycle step 1, `superpowers:brainstorming`
→ `docs/plans/2026-06-28-tier-b-pot-analysis-reader-design.md` (draft BOTH spec pairs) → handoff → `/clear`.
