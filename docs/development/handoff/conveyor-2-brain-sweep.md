# Hand-off — conveyor-2-brain-sweep

**Backlog row:** `docs/development/backlog.md` → «conveyor-2 (Врач)» → "conveyor-2-brain-sweep".
**Design:** `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` (READ FIRST — §4.22
principles + §4.23 decisions are THIS phase's full spec; the rest of the doc is the doctor
conduit, phases ф2–ф9 per the §4.23-A map).
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `94530d61` (§4.23 package `090d0526`; closure/Grill `94530d61`)
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Rewrite the EXISTING LLM brains — `ai/surfaces/lab-operator/` + `ai/surfaces/potential-normalizer/`
+ `ai/common/rules/*` — per the design's §4.23: 12 duplicate families merged into one-home rules
(new `ai/common/rules/uzbek-latin.md`; output-discipline + completeness into `dialog-output.md`;
insist clause scoped into `conductor.md` step 5), calm imperatives replace the ~228 all-caps
markers, normalizer `CLAUDE.md` restructured to the dev-ai-brain house structure, explicit
applicability line on every rule — guarded by a 12-probe eval belt run BEFORE and after. This is
the FIRST implementation phase of the conveyor-2 design (the doctor brain is later born on the
cleaned base).

## LOCKED decisions
- The sweep is its OWN phase and runs FIRST — before any doctor-conduit code (§4.23-A); owner
  2026-07-12.
- The full per-family dedupe map (what leaves which file, where the home is) = §4.23-B items
  1–12 — follow it literally; the 4 zero-context gaps were already fixed there, do not re-derive.
- Eval belt = MEDIUM width: exactly the 12 named probes of §4.23-D (Plan may EXTEND, never
  shrink); «до» snapshot on the OLD brains runs BEFORE any file is touched.
- Hard sequences are NOT de-scripted; the lab «what arrived → what to do» tree keeps EVERY branch
  — wording/caps trim only (§4.23-C).
- `ai/mcp/document-reader/CLAUDE.md` is OUT of scope (already target-style, isolated — §4.23-F).
- Output-format standardization / render style table / any repaint of existing screens —
  REJECTED by the owner 2026-07-12 («вообще ничего не делай»); §7 Out of scope records it; do
  not re-propose. §4.23-B8 (▸-format home = `1-formatting.md` §8) is final.
- Brains run on Sonnet 5 (fix-2b §4.1) — §4.22 style principles are that model's official
  guidance; files ≤200 lines; re-measure tokens with `count_tokens` (Sonnet 5 tokenizer ≈ +30%).
- Every session that edits a brain file invokes `dev-ai-brain` first (its self-review gate closes
  the Execute).

## SCOPE of next step
Write the Plan (invoke `dev-plan`): TDD task list covering — (1) the «до» eval snapshot (12
probes of §4.23-D, acceptance-toolkit style, artefacts under `others/acceptance/`, run against
the CURRENT brains — this task is FIRST and blocks all rewrites); (2) common homes first
(`uzbek-latin.md` NEW · `dialog-output.md` gains output-discipline/completeness/widened Voice ·
`conductor.md` step-5 insist clause), then per-surface files per §4.23-B/C; (3) the §4.23-E
mechanical guards as explicit tasks (drift-lock inventory `grep -rn "ai/surfaces\|ai/common"
tests/` · prompt-build include list for EVERY surface incl. the gitignored
`potential-normalizer/` setup script · `count_tokens` re-measure recorded in this hand-off);
(4) the «после» eval run + comparison; (5) live acceptance for the rest.

## READ-FIRST
1. Design §4.22 + §4.23 — the complete spec of this phase (principles · per-family dedupe map ·
   tone rules · eval belt · mechanical guards · out-of-scope).
2. `.claude/skills/dev-ai-brain/SKILL.md` — house structure + hard rules + self-review gate the
   rewritten files must satisfy.
3. The 16 brain files themselves (994 lines): `ai/surfaces/lab-operator/CLAUDE.md` ·
   `ai/surfaces/potential-normalizer/` (CLAUDE.md + `.claude/rules/1..8`) · `ai/common/rules/*`.
4. `others/acceptance/METHOD.md` + `toolkit/` — the probe style for the §4.23-D eval belt
   (scripted probes, e.g. `k_prompt_probe`).
5. Design §5 Grill — items 3–5 are Plan constraints for the DOCTOR phase, NOT this one; item 7
   is this phase's risk (calm-tone under-trigger → the eval belt is the mitigation).

## GOTCHAS
- **Order is load-bearing:** «до» snapshot → common homes → surfaces. A rewrite before the
  snapshot destroys the baseline forever.
- **Drift-locks grep brain TEXT:** tests referencing `ai/**` content will break (or silently
  green) when text moves — every repoint ships in the SAME task as its move (§4.23-E1).
- **Common rules do NOT auto-include:** the shared-rules include list is enumerated manually per
  surface (builders + the gitignored `potential-normalizer/` setup script,
  memory: `project_potential_normalizer_local_setup`). A new common file outside the list is a
  dead letter (§4.23-E2).
- **Insist-clause scope (§4.23-B4):** the conductor step-5 addition MUST keep the authority
  guard («his own wording/decision within his authority; hard rules → step 6») — without it the
  literalist brain accepts its way past hard rules.
- **Files not named in §B** (`2-glossary` · `4-actions` · `6-pipeline-knowledge`): tone/scope
  pass ONLY, no structural change.
- **normalizer CLAUDE.md is the hottest behavioural file** — its restructure rides on the eval
  belt, not eyeball review (§4.23-C).
- **English examples in `3-examples.md` stay English** (§4.23-F) — translating them is a
  behavioural change, rejected.
- The require-selfverify hook gates plan commits (`## Self-verify` section) — same gate the
  prior phases hit.

## NOT DONE / residual (mandatory)
- Plan not written (next step).
- No brain file was touched this session — by design (§4.22 scope note: texts land at Execute).
- The eval probes do not exist yet — §4.23-D names them; building them is a Plan task.
- The exact shared-rules include mechanism (builder file paths) was NOT verified this session —
  Plan must locate it (`grep` the surface builders + the potential-normalizer setup script).
- process-observations: 1 row appended this session (dev-ai-brain lifecycle wording vs the
  design-pins-logic practice).

## ⚠️ Owner — proposals
- RESOLVED ✅ (owner's explicit chat go, 2026-07-12): dev-ai-brain §Lifecycle rewritten to the
  two-path contract — small brain (≲50 lines) → text fully in design; larger brain / sweep of
  existing brains → text at Execute ONLY with (a) per-file design pins and (b) eval belt +
  «до» snapshot; logic improvisation at Execute stays forbidden. The sweep phase now runs
  under a skill that matches its design. process-observations row closed as ✅ applied.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-12-conveyor-2-brain-sweep-plan.md`
(date = the Plan session's date). Plan budget: ≤16 tasks (§4.23-A hard hatch — exceed → back
to the owner for a re-slice before Execute). At this phase's Post-work: seed
`conveyor-2-capture` (ф2) from the §4.23-A map.

## OUT of scope
- ANY doctor-conduit code (apps/doctor, tables, dispatch, messaging, dialog capture) — later
  phases ф2–ф9 per the design's §4.23-A NINE-phase map (owner-approved 2026-07-12).
- The doctor brain files + §4.23-G corpus weaving — ф5 (born on the cleaned base).
- `ai/mcp/document-reader/` · qa-assistant skills · ANY render/template of existing screens ·
  any output-format standardization (owner-rejected).
