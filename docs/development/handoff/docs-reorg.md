# Hand-off — docs-reorg (docs/ tree + scripts/ignore + 3 authoring skills + cycle wiring)

**Backlog row:** `docs/development/backlog.md` → §infra → "DOCS-REORG".
**Design:** `docs/development/plans/2026-06-30-docs-reorg-design.md` (READ FIRST — the full spec; §3 is the change-list completeness gate, §4.1–4.6 the verbatim edits, §5 Grill, §6 self-review).
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `6e4db8b0`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The `docs/` phase of the repo restructure (order: libs → apps → **docs (this)** → ai). Collapse `docs/`
to TWO buckets — `docs/development/` (unchanged) + `docs/system/{apps/<proj>, libs/<literal code mirror>}`;
delete the 31 flat manager specs (single home is now `ai/`); fold `scripts/` away; trim ignore files;
CREATE three authoring skills (`dev-system-spec`, `dev-manager-skill`, `dev-ai-brain`); WIRE them into the
cycle and DELETE the heavy `## Spec sync` prose from `CLAUDE.md`. Pure docs/tooling move — the assistant
runtime reads `ai/`, never `docs/`, so ZERO behaviour change.

## LOCKED decisions
- **docs/system/ shape** — `apps/<proj>/` (all 7 project doc-trees, incl. webapp + visa — CONCEPTUAL
  grouping) + `libs/<full code-path mirror>` (LITERAL — e.g. `libs/llm/engine/pool.md`). Root
  `docs/logging-events.md` → `docs/system/libs/middleware/dispatcher/logging-events.md`.
- **`ai/` is the SOLE home of manager specs** — delete the 31 flat `docs/<proj>/*.md`; the committed
  `SKILL.md` copies become canonical; `test_qa_skills_mirror_docs` (ai==docs) is REMOVED.
- **visa** = all technical → `docs/system/apps/visa/` (no assistant, no SKILL_PROJECT).
- **scripts/** — delete `probe_lab_document_reader.py` + the `"scripts/*"` ruff rule; dev runbook → folded
  into `.claude/rules/dev-setup.md` (full text in §4.3) + delete file; deploy runbook STAYS in `scripts/`
  (temporary; owner deletes it after the prod local-Bot-API migration). `.dockerignore` `scripts` block stays.
- **`.gitignore`** — remove only the 3 dead `unitalk_recorder/*` lines. **`.dockerignore`** — no change.
- **Three skills** (full English text in §4.5.1–4.5.3) — by artifact: system spec / manager skill / ai brain.
  No "rules" skill (`.claude/rules`/`CLAUDE.md` stay owner-governed).
- **Wiring = Variant B** — `process.md` END gate + pointer lines in `dev-design`/`dev-plan`/`dev-execute`
  + a re-verify task in `dev-post-work`; **CLAUDE.md `## Spec sync` deleted ENTIRELY** (no pointer — the
  obligation lives in always-loaded `process.md` + the 3 skills). Also fix CLAUDE.md's stale path line ~57.
- **skill-creator** is mandatory ONLY for triggered SKILL.md (i.e. inside `dev-manager-skill`), used narrowly
  for description + triggering; brains/rules don't trigger → no skill-creator.

## SCOPE of next step (Plan)
Write the TDD step-plan `docs/development/plans/2026-06-30-docs-reorg.md`. Batch it (run the suite after each):
1. Move system specs → `docs/system/apps/<proj>/**` (per §3 row 1 + §4.1 tree); move `docs/libs/**` →
   `docs/system/libs/<mirror>` (§4.1 table); move root `logging-events.md` into the libs mirror.
2. Delete the 31 flat manager specs (§4.1 list).
3. `scripts/` (§4.2) + `dev-setup.md` (§4.3 full text) + `.gitignore` (§4.4).
4. Create the 3 skill files from §4.5.1–4.5.3 — **UN-ESCAPE the inner fences** (see GOTCHAS).
5. Wiring (§4.6 a–d, Variant B) + CLAUDE.md removal + line-57 fix.
6. **Test retarget/rewrite (§4.6e + §3 row 8) — the hard part:** the 6 `tests/libs/docs/*` drift-locks +
   the functional `tests/lab/test_logging_events.py:19` + comment refs (panels.py, report templates ×6,
   test_render.py, test_compute_finale_preconditions.py). Retarget manager-skill locks `docs/<proj>/` →
   `ai/surfaces/qa-assistant/**/SKILL.md`; retarget `test_docs_system_structure` paths → `docs/system/apps/`;
   keep every lock's non-empty FLOOR (else green-on-empty); repoint "CLAUDE.md § …" citations → `dev-manager-skill`.
7. Skill audit trail (read/skip with proof per `dev-plan`).

## READ-FIRST (Plan session)
1. `docs/development/plans/2026-06-30-docs-reorg-design.md` — the full design (esp. §3 list, §4.1 tree,
   §4.5 skills, §4.6 wiring, §5 Grill).
2. `.claude/rules/process.md` + the `dev-plan` skill — the cycle + plan checklist (read in full).
3. `tests/libs/docs/*.py` — the 6 drift-locks being rewritten (the riskiest work; understand each before planning).
4. `ai/surfaces/qa-assistant/**/skills/*/SKILL.md` — the new target of the manager-skill locks.

## GOTCHAS
- **Fence un-escape (Execute).** The 3 skills in §4.5.1–4.5.3 sit in ` ```markdown ` blocks with inner
  fences written `\``` ` (backslash + triple-backtick). When creating each real `SKILL.md`, replace every
  `\``` ` with a plain triple-backtick, then verify it renders. (Noted at §4.5 head.)
- **Retarget, do not just delete (R4).** Removing the ai==docs mirror lock is safe ONLY if english-only /
  one-string-one-table / no-trainee / flat-clean are RETARGETED to `ai/.../SKILL.md` the same phase — else
  the manager skills lose every guard.
- **Green-on-empty (R3).** A glob lock pointed at a wrong new path passes with ZERO files. Every rewritten
  lock keeps a floor assertion (dir exists AND non-empty).
- **apps/ conceptual vs libs/ literal (R2).** `docs/system/apps/` groups ALL project doc-trees by concept
  (webapp code stays at repo root, visa has no code); only `docs/system/libs/` is a literal code mirror.
  Do NOT "fix" webapp/visa out of `apps/`.
- **Ordering (R1).** Runs after apps-move per the restructure order; the skills' "apps/<proj>/" example is
  forward-looking either way. Docs `apps/` grouping does not require the code move to have happened.
- **Pre-existing dead refs (R6).** Code comments cite `docs/potential/{archive,callback,final}-flow.md`,
  which don't exist today — not caused here; optional cleanup, not blocking.
- **CLAUDE.md beyond the removed section.** Line ~57 ("Business specs: docs/call/ …") is stale → update to
  `Manager skills: ai/…; System specs: docs/system/apps/ + docs/system/libs/`. Grep CLAUDE.md for any other
  `docs/<proj>` ref.
- **Owner-authorized restructure.** This phase edits `.claude/rules/*`, `.claude/skills/*`, `CLAUDE.md` —
  allowed ONLY because the owner authorized this restructure. Stay within the §3/§4 change-list.

## NEXT
**Plan** (owner has signed off the design) — read the design + `process.md` in main context (no subagents),
invoke `dev-plan` → `docs/development/plans/2026-06-30-docs-reorg.md` with the batched move/skill/wiring/test
tasks + skill audit trail. Then tick Plan here (+ commit hash) and re-aim this hand-off at Execute.

## OUT of scope
Behaviour/code-logic changes · the `apps/` code move + `deployment/{prod,dev}` split (own phase) · `libs/`
internals reorg (own phase) · `ai/` brain internals (own phase) · building the deploy migration as a
script/make/profile (YAGNI — one-off, deleted after use) · mass-restyling existing CAPS-heavy brains/rules
(separate owner proposal noted in `dev-ai-brain`).
