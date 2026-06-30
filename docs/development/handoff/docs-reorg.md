# Hand-off — docs-reorg (docs/ tree + scripts/ignore + 3 authoring skills + cycle wiring)

**Backlog row:** `docs/development/backlog.md` → §infra → "DOCS-REORG".
**Design:** `docs/development/plans/2026-06-30-docs-reorg-design.md` (READ FIRST — the full spec; §3 is the change-list completeness gate, §4.1–4.6 the verbatim edits, §5 Grill, §6 self-review).
**Plan:** `docs/development/plans/2026-06-30-docs-reorg.md` (READ FIRST — the 9-task TDD plan; §"Path mapping reference" + §"Self-verify" are the load-bearing parts).

## Checklist
- [x] Design · commit `6e4db8b0`
- [x] Plan · commit `4e6363a8`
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
- **Cross-link repoint = IN (owner, 2026-06-30, Variant 2).** Fix the broken links INSIDE every relocated file
  (system→system, libs→mirror, manager-twin→`ai/` skill, root logging-events→libs mirror) — plan rules 1–5 +
  the grep gate. **`webapp/.claude/rules/webapp-dev-plan.md` = UNTOUCHED** (owner: separate concern, not even a
  proposal). Active `lab3` hand-off cross-links ARE repointed (Task 9, pre-authorised `docs/development/`).

## SCOPE of next step (Execute)
Implement `docs/development/plans/2026-06-30-docs-reorg.md` task-by-task (inline TDD, subagents FORBIDDEN),
suite green + checkpoint commit after EACH. Task order (chosen for green-after-each):
1. Retarget the 4 manager-skill content locks `docs/<proj>/` → `ai/.../SKILL.md` (+ citation repoint). Stays green.
2. Delete the `ai==docs` mirror lock (`test_qa_skills_mirror_docs.py`).
3. Rewrite `test_docs_system_structure.py` to the `docs/system/{apps,libs}` tree → RED (intended).
4. `git mv` system+libs specs into `docs/system/` + repoint internal cross-links (rules 1–5 + gate) +
   functional test + 6 code-comment refs → structure lock GREEN, full suite green.
5. Delete the 31 flat manager specs (+ flat-gone floor).
6. `scripts/` fold → `dev-setup.md` (§4.3 verbatim) + compose comments + `.gitignore` + pyproject + intake.md.
7. Create the 3 skills (§4.5.1–4.5.3) — **UN-ESCAPE fences** (grep `\x60{3}` == 0).
8. Wiring (§4.6 a–d) + CLAUDE `## Spec sync` deletion + line-57 fix.
9. Repoint the active `lab3` hand-off cross-links.
Then run `/prove-pure-move <pre-phase commit> md` (this is a move WITH intended link edits, NOT a pure move —
eyeball every diff is a path-string repoint), `dev-execute §6` self-audit, set `NEXT: Post-work`, commit, `/clear`.

## READ-FIRST (Execute session)
1. `docs/development/plans/2026-06-30-docs-reorg.md` — the 9-task plan (Path-mapping reference + Self-verify are load-bearing).
2. `docs/development/plans/2026-06-30-docs-reorg-design.md` — §4.1 tree, §4.3 dev-setup text, §4.5.1–4.5.3 skill bodies (verbatim source for Task 7), §4.6 wiring.
3. `.claude/rules/process.md` + the `dev-execute` skill — read in full before acting.
4. A sample `ai/.../skills/call-access/SKILL.md` — the retarget target shape (frontmatter `name:` == folder name; banner present).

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
- **Verified at Plan (don't re-derive):** all 31 flat specs are byte-identical to their `ai/.../SKILL.md`
  (so retargeting locks to `ai/` stays green); every ai SKILL `name:` == its folder name (`<proj>-<stem>`) +
  has the STRICT-RULE banner; NO build/setup `.sh` reads `docs/` (the ONLY functional doc-ref is
  `tests/lab/test_logging_events.py:19`). Baseline `pytest tests/libs/docs` = 46 passed.
- **Frontmatter-name lock change (Task 1, easy to miss):** retargeted `flat_clean` must compare `name:` to the
  SKILL's PARENT FOLDER name (file is always `SKILL.md`, stem="SKILL"), NOT `f.stem`. Assert `name == f.parent.name`.
- **Two project tuples in `flat_clean` (preserve exactly):** content scan over 5 (`_PROJECTS`, lab EXCLUDED);
  floor/frontmatter/500-line over 6 (`_SKILL_PROJECTS`, lab included). Do NOT change coverage; only the root.
- **lab-operator.md / document-reader.md in the lab3 hand-off were ALREADY dead** (brains live in `ai/`, never
  existed under `docs/lab/system/normalizer/` or `docs/libs/vision/`) → Task 9 points them at `ai/...CLAUDE.md`.
- **Stale-ref gate is the proof for Variant 2:** `grep -rnE 'docs/(…proj…)/|docs/libs/|docs/logging-events\.md'
  docs/system/` MUST be empty; new paths read `docs/system/apps/<proj>/` (substring `apps/<proj>/`, not `docs/<proj>/`).

## NEXT
**Execute** — invoke `dev-execute`, implement `docs/development/plans/2026-06-30-docs-reorg.md` task-by-task
(inline TDD, suite green + commit after each), then `/prove-pure-move md` + the §6 self-audit, set
`NEXT: Post-work`, commit, `/clear`.

## OUT of scope
Behaviour/code-logic changes · the `apps/` code move + `deployment/{prod,dev}` split (own phase) · `libs/`
internals reorg (own phase) · `ai/` brain internals (own phase) · building the deploy migration as a
script/make/profile (YAGNI — one-off, deleted after use) · mass-restyling existing CAPS-heavy brains/rules
(separate owner proposal noted in `dev-ai-brain`).
