# Hand-off — docs-reorg (docs/ tree + scripts/ignore + 3 authoring skills + cycle wiring)

**Backlog row:** `docs/development/backlog.md` → §infra → "DOCS-REORG".
**Design:** `docs/development/plans/2026-06-30-docs-reorg-design.md` (READ FIRST — the full spec; §3 is the change-list completeness gate, §4.1–4.6 the verbatim edits, §5 Grill, §6 self-review).
**Plan:** `docs/development/plans/2026-06-30-docs-reorg.md` (READ FIRST — the 9-task TDD plan; §"Path mapping reference" + §"Self-verify" are the load-bearing parts).

## Checklist
- [x] Design · commit `6e4db8b0`
- [x] Plan · commit `4e6363a8`
- [x] Execute · commits `a374fa8e..5e1f6dca` (9 task commits + §6 lint cleanup)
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

## SCOPE of next step (Post-work)
All 9 Execute tasks are DONE + committed (see Checklist range). Post-work runs the sequential quality
gate (`dev-post-work`): §0 full-suite verify → §1 `/lint` → §2 conditional gates → §3 `/test-quality`
→ §4 `/audit` → §5 `/pr-review-toolkit:review-pr` → §6 final verify → §7 `/commit` → §8 close the
phase (DELETE this hand-off + the plan + the backlog row; orphan-sweep; this is the design's LAST &
ONLY phase, so DELETE the design too; then SEED the next phase if one exists — `apps-move` is the next
restructure phase per the order libs→apps→docs→ai; check the backlog).
- **§2 conditional gates that DO NOT trigger here:** `/db-audit` (no SQL/repo), `/mock-sync` (no
  `bot.*`/update-type change), `/e2e` (no feature flow), `/perf` (no hot path). The new doc-artifact
  re-verify trigger (`dev-system-spec`/`dev-manager-skill`/`dev-ai-brain` self-review) is N/A — this
  phase created those SKILLS but touched no feature's spec/skill/brain content.
- **Known suite state Post-work will see:** `pytest tests/` = 5336 passed, 1 xfailed, + 3
  PRE-EXISTING `tests/qa/scenarios/test_owner_report_e2e.py` fails (`'Помощник' in 'У вас нет доступа'`
  — manager-access in the E2E fixture). STASH-PROVEN pre-existing on the clean pre-phase tree
  (4f9fda92); NOT caused by this phase. Post-work §0 must treat these 3 as the known baseline, not a
  regression — but they ARE a real pre-existing bug worth triaging separately.

## READ-FIRST (Post-work session)
1. `.claude/rules/process.md` + the `dev-post-work` skill — read in full; it is the sequential gate.
2. `docs/development/plans/2026-06-30-docs-reorg.md` — the executed plan (Task list + the Execute amendment note at Task 6 Step 2).
3. `.harden/ledger.md` — the Execute step ledger (what was done + the divergences handled).
4. This hand-off's SCOPE block — the known suite state (3 pre-existing owner_report fails) + which conditional gates do/don't trigger.

## GOTCHAS (✅ = handled in Execute; carry the knowledge into Post-work)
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

## EXECUTE — what actually happened (new knowledge for Post-work)
- **Moves verified pure-except-links.** `/prove-pure-move 4f9fda92 md` (move-with-edits): all 73 moved
  files' `-`/`+` pairs differ ONLY in a repointed path string; rest byte-identical. The big global
  multiset delta (22343→18351 md lines) is fully explained: 31 deleted duplicate specs (content lives
  on once in `ai/`), 3 new authoring skills added, dev-runbook folded, CLAUDE `## Spec sync` removed.
- **Repoint done by a scripted rules-1–5 pass** (scratchpad `repoint.py`), then the gate proved
  `docs/system/` has zero stale `docs/<proj>`/`docs/libs`/`docs/logging-events.md` refs.
- **`docs/` now = `development/` + `system/` ONLY** (the 6 emptied source dirs were auto-removed by git).
- **`scripts/` survives with one file** (`migrate_to_local_bot_api.md`, + an in-file uid-1001-bake note).
- **2 PLAN AMENDMENTS (committed in the plan):** (a) `.env.example:58` had an un-enumerated dangling
  `scripts/dev_local_bot_api.md` ref → repointed to `dev-setup.md`; (b) the `[tool.ruff.lint.per-file-ignores]`
  section held ONLY the `scripts/*` rule → removed the whole now-empty section.

## ⚠️ Owner — proposals (PROPOSE only — never applied)
1. **`dev-design` «Relocation completeness» grep missed `.env*` — APPLIED (owner-authorized 2026-06-30).**
   The rule listed tests / drift-locks / fixtures / `.gitignore` / `.dockerignore` / Dockerfile / docs —
   but NOT `.env.example`, which carried a real dangling runbook ref this phase (caught only by Execute's
   repo-wide grep). FIX applied: the reference-site checklist now also names config templates
   (`.env.example`, `pyproject.toml`, compose comments). *Remaining (owner):* optionally `/harden-skill dev-design`.
2. **`/prove-pure-move` `$1`-collision bug — FIXED this session (owner-authorized 2026-06-30).** Root
   cause: the script's `extract()` used a bash positional `$1` for the worktree path, but Claude Code
   substitutes the slash-command placeholders `$1..$9` into the command text BEFORE bash runs — so the
   first arg (`md`) overwrote `$1`, making it `find "md"` → scan a nonexistent `md/` dir → FALSE
   `IDENTICAL` (empty==empty). I ran a corrected version by hand during Execute, then (with owner go)
   patched the command: `extract()` now takes the path via a named `$ROOT` (never substituted), set on
   its own line before each call, with a comment so nobody reverts it. Verified: re-run reads the real
   trees (baseline=22343 / head=18393 md lines), no false IDENTICAL. *Remaining (owner):* consider
   `/harden-skill prove-pure-move` to lock it (ties to the prior pipefail-fix flag in memory).
3. **Plan's `test_flat_manager_specs_deleted` snippet shipped >88-col lines (3 × E501) — APPLIED
   (owner-authorized 2026-06-30).** Verbatim-copying a plan code block introduced lint debt the task's
   own suite run didn't catch (only `/lint` did). The code was fixed inline during Execute (5e1f6dca);
   FIX applied to the skill: `dev-plan` §5 LINT bullet now requires any embedded copy-verbatim snippet to
   already satisfy the ≤88-col limit.

## NEXT
**Post-work** — invoke `dev-post-work`, run the sequential gate §0→§8 (treat the 3 pre-existing
owner_report fails as the known baseline, NOT a regression), then DELETE this hand-off + the plan +
the design (LAST phase of this design) + the backlog row, orphan-sweep, seed the next restructure
phase (`apps-move`) if the backlog carries it, commit, `/clear`.

## OUT of scope
Behaviour/code-logic changes · the `apps/` code move + `deployment/{prod,dev}` split (own phase) · `libs/`
internals reorg (own phase) · `ai/` brain internals (own phase) · building the deploy migration as a
script/make/profile (YAGNI — one-off, deleted after use) · mass-restyling existing CAPS-heavy brains/rules
(separate owner proposal noted in `dev-ai-brain`).
